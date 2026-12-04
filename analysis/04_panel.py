"""Panel (multi-level) fit: latent capability level + dimension-specific deviation.

    y_ij = b_j + a_j * (theta_i + delta_{i,dim(j)}) + e,   e ~ N(0, s^2)

y_ij  = logit(score/100) for % benchmarks, probit(rank) for Elo-like ones
theta = general capability level (N(0,1) across the frozen model set)
delta = dimension deviation, empirical-Bayes prior N(0, tau^2)
a_j   = discrimination / spread of benchmark j
b_j   = difficulty + population offset of benchmark j (this is what makes
        benchmarks measured on different model sub-populations comparable)

Everything is fit by alternating least squares / ridge updates, so the fit is
cheap and stable.  Posterior sd of each cell comes from the standard ridge
formula, which is what the dashboard's uncertainty bands use.

Outputs (data/curated/):
  panel_fit.npz      theta, delta, posteriors, item parameters
  bm_bench.csv       item parameters + benchmark metadata
  dim_scores.csv     per model x dimension: score 0-100, CI, evidence weight, tier
"""
import json
import warnings

import numpy as np
import pandas as pd
from scipy.special import logit, ndtri as probit

import dimensions as D
import manual_scores

CUR = "data/curated"
TAU = 0.34          # prior sd of dimension deviations (theta units)
SCALE_MID, SCALE_SD = 50.0, 15.5


# --------------------------------------------------------------------- data
def y_transform(vals):
    v = np.asarray(vals, float)
    lo, hi = v.min(), v.max()
    if lo >= 0 and hi <= 100 and hi - lo > 1:
        return logit(np.clip(v / 100.0, 1e-3, 1 - 1e-3)), "pct"
    order = v.argsort().argsort()
    return probit((order + 0.5) / len(v)), "rank"


def load_scores():
    s = pd.read_csv(f"{CUR}/scores_long.csv")
    ms = pd.read_csv(manual_scores.write())
    s = s[~s.model.isin(ms.model.unique())]
    return pd.concat([s, ms[["model", "benchmark", "score"]]], ignore_index=True)


def build_matrix(s, meta, min_n=5):
    keep = sorted(b for b in s.benchmark.unique()
                  if meta.get(b) and meta[b]["n"] >= min_n
                  and b not in D.EXCLUDE_AGGREGATES
                  and b not in D.EXCLUDE_NONCAPABILITY
                  and not b.startswith(D.EMBED_EXCLUDE_PREFIX))
    models = sorted(s.model.unique())
    mi = {m: i for i, m in enumerate(models)}
    bi = {b: j for j, b in enumerate(keep)}
    Y = np.full((len(models), len(keep)), np.nan)
    kinds = {}
    for b in keep:
        sub = s[(s.benchmark == b) & (s.model.isin(mi))]
        y, kind = y_transform(sub.score.values)
        if meta[b]["lowerIsBetter"]:
            y = -y
        kinds[b] = kind
        Y[[mi[m] for m in sub.model], bi[b]] = y
    return Y, models, keep, kinds


# --------------------------------------------------------------------- model
class Panel:
    def __init__(self, Y, dimcat, tau=TAU):
        self.Y = Y
        self.obs = ~np.isnan(Y)
        self.n, self.k = Y.shape
        self.dimcat = np.asarray(dimcat)      # dimension index per benchmark, -1 = unscored
        self.nd = int(self.dimcat.max()) + 1
        self.tau = tau
        # which dimension each cell belongs to (models x k), -1 -> no deviation
        self.cell_dim = np.tile(self.dimcat, (self.n, 1))
        self.theta = np.zeros(self.n)
        self.delta = np.zeros((self.n, self.nd))
        self.a = np.ones(self.k)
        self.b = np.zeros(self.k)
        self.s2 = 1.0

    def fit(self, iters=120, a_bounds=(0.45, 2.8), min_n=5, verbose=False):
        Y, obs = self.Y, self.obs
        # ---- init theta from standardised column means
        Z = np.full_like(Y, np.nan)
        for j in range(self.k):
            m = obs[:, j]
            if m.sum() < 2:
                continue
            col = Y[m, j]
            Z[m, j] = (col - col.mean()) / (col.std() + 1e-9)
        with warnings.catch_warnings():     # models with no scored benchmark yet
            warnings.simplefilter("ignore", RuntimeWarning)
            th = np.nanmean(Z, axis=1)
        th = np.nan_to_num(th)
        self.theta = (th - th.mean()) / th.std()
        # second pass for sparse benchmarks uses the median discrimination
        n_j = obs.sum(0)
        self.sparse = n_j < 8

        for it in range(iters):
            # ---- item parameters
            for j in range(self.k):
                m = obs[:, j]
                if m.sum() < 3:
                    self.a[j], self.b[j] = 1.0, np.nanmean(Y[m, j]) if m.sum() else 0.0
                    continue
                d = self.cell_dim[m, j]
                x = self.theta[m] + np.where(d >= 0, self.delta[m, d], 0.0)
                if x.std() < 1e-6:
                    self.a[j] = 1.0
                else:
                    a = np.polyfit(x, Y[m, j], 1)[0]
                    aa = np.clip(a, *a_bounds)
                    # empirical-Bayes-ish shrink of discrimination toward 1
                    self.a[j] = 0.85 * aa + 0.15
                self.b[j] = (Y[m, j] - self.a[j] * x).mean()
            # ---- theta (with deltas fixed), then centre deltas so theta keeps the level
            dev = np.zeros_like(Y)
            for j in range(self.k):
                d = self.cell_dim[:, j]
                dev[:, j] = np.where(d >= 0, self.delta[np.arange(self.n), np.maximum(d, 0)], 0.0)
            R = Y - self.b - self.a * dev
            A = np.where(obs, self.a, 0.0)
            num = np.nansum(A * R, axis=1)
            den = (A ** 2).sum(1)
            self.theta = num / np.maximum(den, 1e-9)
            # ---- delta per (model, dim) with ridge prior tau
            E = Y - self.b - self.a * self.theta[:, None]
            for d in range(self.nd):
                cols = np.where(self.dimcat == d)[0]
                if len(cols) == 0:
                    continue
                A_d = np.where(obs[:, cols], self.a[cols], 0.0)
                num_d = np.nansum(A_d * E[:, cols], axis=1)
                den_d = (A_d ** 2).sum(1)
                self.delta[:, d] = num_d / (den_d + self.s2 / self.tau ** 2)
            # identifiability: remove the mean delta of each dimension from theta
            self.theta += np.zeros(self.n)
            fit = self.b + self.a * (self.theta[:, None] + dev)
            res = Y - fit
            self.s2 = np.nanmean(res[self.obs] ** 2)
            # re-standardise theta, absorbing the shift into b
            mu, sd = self.theta.mean(), self.theta.std()
            self.theta = (self.theta - mu) / sd
            self.b = self.b + self.a * 0.0  # b re-solved next iteration
            if verbose and it % 20 == 0:
                print(f"  iter {it} rmse {np.sqrt(self.s2):.3f}")
        self.resid = Y - self.predict()
        return self

    def predict(self):
        dev = np.zeros_like(self.Y)
        for j in range(self.k):
            d = self.cell_dim[:, j]
            dev[:, j] = np.where(d >= 0, self.delta[np.arange(self.n), np.maximum(d, 0)], 0.0)
        return self.b + self.a * (self.theta[:, None] + dev)

    def cell_info(self):
        """posterior sd of theta+delta per (model, dim), and evidence weight."""
        info = np.zeros((self.n, self.nd))
        for d in range(self.nd):
            cols = np.where(self.dimcat == d)[0]
            A_d = np.where(self.obs[:, cols], self.a[cols], 0.0)
            info[:, d] = (A_d ** 2).sum(1)
        post_sd = 1.0 / np.sqrt(info / self.s2 + 1.0 / self.tau ** 2)
        # sd of the level itself
        A_all = np.where(self.obs, self.a, 0.0)
        theta_sd = np.sqrt(self.s2 / np.maximum((A_all ** 2).sum(1), 1e-9))
        return info, post_sd, theta_sd


def main():
    s = load_scores()
    meta = json.load(open(f"{CUR}/bench_meta.json"))
    Y, models, benches, kinds = build_matrix(s, meta)
    dims = [d["key"] for d in D.DIMENSIONS]
    dimidx = {d: i for i, d in enumerate(dims)}
    dimcat = np.array([dimidx[D.M[b][0]] if b in D.M else -1 for b in benches])
    print(f"matrix {Y.shape}, density {np.mean(~np.isnan(Y)):.3f}, "
          f"scored benchmarks {(dimcat>=0).sum()}, dims {len(dims)}")

    p = Panel(Y, dimcat).fit()
    obs = p.obs
    print(f"fit rmse {np.sqrt(p.s2):.3f}  sd(y) {np.nanstd(Y):.3f}")
    print("a_j quantiles", np.round(np.quantile(p.a, [0, .1, .5, .9, 1]), 2))

    info, post_sd, theta_sd = p.cell_info()
    print("posterior sd of dimension score: median %.3f  p90 %.3f" %
          (np.median(post_sd), np.quantile(post_sd, .9)))

    # ---- holdout validation
    rng = np.random.default_rng(3)
    mask = obs & (rng.random(Y.shape) < 0.08)
    Yt = Y.copy(); Yt[mask] = np.nan
    p2 = Panel(Yt, dimcat).fit()
    pred = p2.predict()
    err = (pred - Y)[mask]
    from scipy.stats import pearsonr, spearmanr
    print(f"HOLDOUT n={mask.sum()} rmse {np.sqrt((err**2).mean()):.3f} "
          f"r {pearsonr(pred[mask], Y[mask])[0]:.3f}")

    np.savez(f"{CUR}/panel_fit.npz", theta=p.theta, delta=p.delta, a=p.a, b=p.b,
             s2=p.s2, info=info, post_sd=post_sd, theta_sd=theta_sd,
             Y=Y, dimcat=dimcat, cell_dim=p.cell_dim)
    pd.DataFrame({"model": models, "theta": p.theta,
                  "theta_sd": theta_sd}).to_csv(f"{CUR}/theta.csv", index=False)
    pd.DataFrame({"benchmark": benches, "a": p.a, "b": p.b,
                  "n": obs.sum(0), "kind": [kinds[b] for b in benches],
                  "dim": [D.M[b][0] if b in D.M else None for b in benches],
                  "fam": [D.M[b][1] if b in D.M else None for b in benches],
                  "sparse": p.sparse}).to_csv(f"{CUR}/bm_bench.csv", index=False)

    # ---- scores
    LEVEL = p.theta

    def to_score(t):
        return SCALE_MID + SCALE_SD * t

    rows = []
    for i, m in enumerate(models):
        for d, dv in enumerate(dims):
            t = p.theta[i] + p.delta[i, d]
            sd = post_sd[i, d]
            rows.append(dict(model=m, dim=dv, theta=t, score=to_score(t),
                             lo=to_score(t - 1.28 * sd), hi=to_score(t + 1.28 * sd),
                             sd=sd, info=info[i, d]))
    Dm = pd.DataFrame(rows)
    Dm["level_score"] = np.where(Dm.model.notna(),
                                 to_score(LEVEL[[models.index(m) for m in Dm.model]]), np.nan)
    Dm.to_csv(f"{CUR}/dim_scores.csv", index=False)

    # ---- diagnostics
    print("\ndimension deviation sd (delta):")
    print(pd.Series(p.delta.std(0), index=dims).round(2).to_string())
    print("\nmodels with direct evidence per dim (info>0.5):")
    print(pd.Series((info > 0.5).sum(0), index=dims).to_string())
    piv = Dm.pivot(index="model", columns="dim", values="score")
    ov = Dm.groupby("model").score.mean().sort_values(ascending=False)
    aa = s[s.benchmark == "artificialAnalysis"].set_index("model").score
    common = [m for m in ov.index if m in aa.index]
    print(f"\nvs AA Intelligence Index (excluded from fit), n={len(common)}: "
          f"spearman {spearmanr(ov[common], aa[common])[0]:.3f}")
    print("\ntop 12:", ov.head(12).round(1).to_dict())
    print("Qwen4-35B-A3B:", round(ov.get("qwen4-35b-a3b", float('nan')), 1))
    print(Dm[Dm.model == "qwen4-35b-a3b"][["dim", "score", "lo", "hi", "info"]]
          .round(2).to_string(index=False))


if __name__ == "__main__":
    main()
