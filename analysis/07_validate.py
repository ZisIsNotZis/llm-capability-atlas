"""Validate the profile (dimension-deviation) part of the panel.

Questions:
 1. Do dimension deviations carry out-of-sample signal at all?  Mask whole
    (model, dimension) blocks, refit, and compare predicting the masked block
    with the model's own profile vs with its overall level alone.
 2. How sensitive is the fit to the delta prior tau?
 3. Is the profile structure plausible (eyeball a few known models)?
 4. How much of the between-axis correlation is just the general factor?
"""
import json
import numpy as np
import pandas as pd
from scipy.stats import pearsonr, spearmanr

import dimensions as D
from importlib import import_module

P = import_module("04_panel")


def prep():
    s = P.load_scores()
    meta = json.load(open(f"{P.CUR}/bench_meta.json"))
    Y, models, benches, kinds = P.build_matrix(s, meta)
    dims = [d["key"] for d in D.DIMENSIONS]
    dimidx = {d: i for i, d in enumerate(dims)}
    dimcat = np.array([dimidx[D.M[b][0]] if b in D.M else -1 for b in benches])
    return Y, models, benches, dims, dimcat, meta


def block_mask(Y, dimcat, frac=0.12, seed=7):
    """Mask whole model x dimension blocks (>=2 observed cells)."""
    rng = np.random.default_rng(seed)
    n, k = Y.shape
    obs = ~np.isnan(Y)
    m = np.zeros_like(obs)
    for d in np.unique(dimcat[dimcat >= 0]):
        cols = np.where(dimcat == d)[0]
        cnt = obs[:, cols].sum(1)
        for i in np.where(cnt >= 2)[0]:
            if rng.random() < frac:
                m[i, cols] = obs[i, cols]
    return m


def main():
    Y, models, benches, dims, dimcat, meta = prep()
    ND = len(dims)
    print(f"matrix {Y.shape} density {np.mean(~np.isnan(Y)):.3f}")

    # ---------- 1. block holdout
    M = block_mask(Y, dimcat)
    print(f"masked {M.sum()} cells in {(M.any(1)).sum()} models")
    Yt = Y.copy(); Yt[M] = np.nan
    p = P.Panel(Yt, dimcat).fit()
    pred = p.predict()
    errT = (pred - Y)[M]
    # level-only baseline: same theta but no deviation
    lev = p.b[None, :] + p.a[None, :] * p.theta[:, None]
    errL = (lev - Y)[M]
    print(f"block-holdout  n={M.sum()}  profile rmse {np.sqrt((errT**2).mean()):.3f} "
          f"r {pearsonr(pred[M], Y[M])[0]:.3f}")
    print(f"               level-only rmse {np.sqrt((errL**2).mean()):.3f} "
          f"r {pearsonr(lev[M], Y[M])[0]:.3f}")
    # per-dimension breakdown
    rows = []
    for d in range(ND):
        cols = np.where(dimcat == d)[0]
        mm = np.zeros_like(M); mm[:, cols] = M[:, cols]
        if mm.sum() < 20:
            continue
        e1 = (pred - Y)[mm]; e0 = (lev - Y)[mm]
        rows.append(dict(dim=dims[d], n=int(mm.sum()),
                         profile=round(float(np.sqrt((e1**2).mean())), 3),
                         level=round(float(np.sqrt((e0**2).mean())), 3),
                         gain=round(float(1 - (e1**2).mean() / (e0**2).mean()), 3)))
    print(pd.DataFrame(rows).to_string(index=False))

    # ---------- 2. tau sensitivity (cell-level holdout)
    rng = np.random.default_rng(11)
    obs = ~np.isnan(Y)
    mask = obs & (rng.random(Y.shape) < 0.08)
    Yc = Y.copy(); Yc[mask] = np.nan
    print("\ntau sensitivity (8% cell holdout)")
    for tau in (0.2, 0.34, 0.5, 0.7, 1.0):
        q = P.Panel(Yc, dimcat, tau=tau).fit()
        pr = q.predict()
        e = (pr - Y)[mask]
        print(f"  tau={tau:<4} rmse {np.sqrt((e**2).mean()):.3f}  r {pearsonr(pr[mask], Y[mask])[0]:.3f}  "
              f"delta sd {q.delta.std():.3f}")

    # ---------- 3. plausibility: profile of a few models
    p = P.Panel(Y, dimcat).fit()
    print("\ndelta (profile) for familiar models [theta units, x15.5 = scale points]")
    tab = pd.DataFrame(p.delta, index=models, columns=dims).round(2)
    show = [m for m in ["claude-opus-5-5", "claude-fable-5-2", "gemini-4-carbon",
                        "qwen4-35b-a3b", "gemma-4-31b", "gpt-oss-120b", "deepseek-v4-1-flash",
                        "claude-haiku-5-5", "grok-4-6", "mistral-large-4"] if m in tab.index]
    print(tab.loc[show].to_string())
    print("\nper-axis delta sd:", tab.std().round(2).to_dict())

    # ---------- 4. correlation decomposition
    dimscore = pd.DataFrame(p.theta[:, None] + p.delta, index=models, columns=dims)
    corr = dimscore.corr()
    resid = dimscore.sub(dimscore.mean(1), axis=0)
    print(f"\nmean pairwise r of raw dimension scores: "
          f"{(corr.values.sum() - ND) / (ND * (ND - 1)):.3f}")
    print(f"mean pairwise r of profile residuals:    "
          f"{(resid.corr().values.sum() - ND) / (ND * (ND - 1)):.3f}")

    # ---------- 5. split-half reliability of delta
    s = P.load_scores()
    f = s.groupby(["model", "benchmark"]).score.first().reset_index()
    f["fam"] = f.benchmark.map(lambda b: D.M[b][1] if b in D.M else None)
    f = f.dropna(subset=["fam"])
    fams = sorted(f.fam.unique())
    half = set(fams[::2])
    out = {}
    for name, keep in (("A", half), ("B", set(fams) - half)):
        s2 = f[f.fam.isin(keep)]
        meta2 = {b: meta[b] for b in meta if any(s2.benchmark == b)}
        Y2, m2, b2, k2 = P.build_matrix(s2, meta2)
        dc2 = np.array([dims.index(D.M[b][0]) if b in D.M else -1 for b in b2])
        q = P.Panel(Y2, dc2).fit()
        # a half-sample can miss the last dimension entirely: Panel derives nd from dimcat,
        # so map its columns back onto the full dimension list and leave the gaps NaN
        cols = dims[:q.delta.shape[1]]
        out[name] = pd.DataFrame(q.delta, index=m2, columns=cols).reindex(columns=dims)
    common = out["A"].index.intersection(out["B"].index)
    A_, B_ = out["A"].loc[common], out["B"].loc[common]
    # profile shape: correlate each model's 14-dim profile between the two halves
    per_model = A_.corrwith(B_, axis=1).dropna()
    # per dimension: correlate the deviation across models between the two halves
    per_dim = {d: A_[d].corr(B_[d]) for d in dims}
    print(f"\nsplit-half reliability of the profile: per-model shape r "
          f"{per_model.mean():.2f} (median {per_model.median():.2f}, n={len(per_model)})")
    print("  per dimension across models: " +
          "  ".join(f"{d} {v:.2f}" for d, v in per_dim.items() if v == v))


if __name__ == "__main__":
    main()
