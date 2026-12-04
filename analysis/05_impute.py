"""Fill unmeasured capability axes from a model's measured profile.

The panel gives theta (level) and delta (per-axis deviation) where evidence
exists.  For a model with no evidence on axis d, the panel leaves delta=0, i.e.
it falls back to the level.  Here we do better: learn, across models that were
measured on several axes, how deviations on one axis co-vary with deviations on
the others (ridge, per target axis), and use that to predict the missing ones.

Validation is a genuine blind test: fit the mapping on half the models, then
predict the *measured* deviations of the other half and score them.
"""
import json
import numpy as np
import pandas as pd
from scipy.stats import pearsonr, spearmanr

import dimensions as D

CUR = "data/curated"
DIMS = [d["key"] for d in D.DIMENSIONS]
SCALE_MID, SCALE_SD = 50.0, 15.5
LAMBDA = 1.0          # ridge strength on the cross-axis mapping


def load():
    f = np.load(f"{CUR}/panel_fit.npz", allow_pickle=True)
    return f


def crossfit(delta, info, lam=LAMBDA):
    """Return (B, mu, resid_sd) where B[d] maps other-axis deltas -> axis d."""
    ND = delta.shape[1]
    B = np.zeros((ND, ND))
    resid_sd = np.zeros(ND)
    for d in range(ND):
        rows = np.where(info[:, d] > 0.5)[0]
        if len(rows) < 15:
            continue
        X = delta[rows].copy()
        X[:, d] = 0.0                       # never use the target axis itself
        y = delta[rows, d]
        # standardise columns so the ridge penalty is comparable
        sd = X.std(0); sd[sd < 1e-6] = 1.0
        Xs = X / sd
        A = Xs.T @ Xs + lam * np.eye(ND)
        A[d, d] += 1e3                      # target column is zero anyway
        b = np.linalg.solve(A, Xs.T @ y)
        b = b / sd
        b[d] = 0.0
        B[d] = b
        pred = X @ b
        resid_sd[d] = float(np.sqrt(((y - pred) ** 2).mean()))
    return B, resid_sd


def blind_test(delta, info, seed=5):
    rng = np.random.default_rng(seed)
    models = np.arange(delta.shape[0])
    rng.shuffle(models)
    A, Bm = models[: len(models) // 2], models[len(models) // 2:]
    b, rsd = crossfit(delta[A], info[A])
    rows = []
    for d, name in enumerate(DIMS):
        sel = Bm[info[Bm, d] > 0.5]
        if len(sel) < 10:
            continue
        X = delta[sel].copy(); X[:, d] = 0.0
        pred = X @ b[d]
        true = delta[sel, d]
        rows.append(dict(dim=name, n=len(sel),
                         r=round(float(pearsonr(pred, true)[0]), 2),
                         rmse_pred=round(float(np.sqrt(((pred - true) ** 2).mean())), 3),
                         rmse_zero=round(float(np.sqrt((true ** 2).mean())), 3)))
    return pd.DataFrame(rows)


def main():
    f = load()
    theta, delta, info = f["theta"], f["delta"], f["info"]
    s2 = float(f["s2"])
    models = sorted(pd.read_csv(f"{CUR}/dim_scores.csv").model.unique())
    print("blind cross-axis prediction (half the models held out):")
    t = blind_test(delta, info)
    print(t.to_string(index=False))
    print(f"median r {t.r.median():.2f}, total rmse gain "
          f"{1 - t.rmse_pred.sum() / t.rmse_zero.sum():.3f}")

    B, resid_sd = crossfit(delta, info)
    d_hat = delta.copy()
    for d in range(len(DIMS)):
        miss = np.where(info[:, d] <= 0.5)[0]
        if len(miss) == 0 or not B[d].any():
            continue
        X = delta[miss].copy(); X[:, d] = 0.0
        d_hat[miss, d] = X @ B[d]

    # ---- scores with three evidence tiers
    rows = []
    for i, m in enumerate(models):
        for d, name in enumerate(DIMS):
            if info[i, d] >= 1.0:
                tier, sd = 2, float(f["post_sd"][i, d])
                est = theta[i] + delta[i, d]
            elif info[i, d] > 0:
                tier, sd = 1, float(f["post_sd"][i, d])
                est = theta[i] + delta[i, d]
            else:
                tier = 0
                # uncertainty of a missing axis: regression residual + level uncertainty
                sd = float(np.sqrt(resid_sd[d] ** 2 + (f["theta_sd"][i]) ** 2))
                est = theta[i] + d_hat[i, d]
            sd = max(sd, 0.18)
            rows.append(dict(model=m, dim=name, theta=theta[i], delta=d_hat[i, d], est=est,
                             score=SCALE_MID + SCALE_SD * est,
                             lo=SCALE_MID + SCALE_SD * (est - 1.28 * sd),
                             hi=SCALE_MID + SCALE_SD * (est + 1.28 * sd),
                             sd=sd, info=float(info[i, d]), tier=tier,
                             level_score=SCALE_MID + SCALE_SD * theta[i]))
    df = pd.DataFrame(rows)
    df.to_csv(f"{CUR}/dim_scores_imp.csv", index=False)
    print(f"\nwrote dim_scores_imp.csv  {len(df)} rows  "
          f"tiers {df.tier.value_counts().sort_index().to_dict()}")
    print("mean |delta| by tier:", df.groupby("tier").delta.apply(lambda s: s.abs().mean()).round(3).to_dict())
    t.to_csv(f"{CUR}/impute_validation.csv", index=False)


if __name__ == "__main__":
    main()
