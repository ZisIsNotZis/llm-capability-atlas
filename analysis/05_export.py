"""Export a single JSON payload for the interactive dashboard.

Reads the curated tables produced by 01_matrix.py / 04_panel.py and writes
dashboard/atlas_data.js  (assigned to `window.ATLAS`), plus a compact
data/atlas_export.json for programmatic use.
"""
import json
import re
import numpy as np
import pandas as pd
from pathlib import Path

import dimensions as D

CUR = "data/curated"
RAW = "data/raw"
OUT_JS = "dashboard/atlas_data.js"
OUT_JSON = "data/atlas_export.json"

DIMS = [d["key"] for d in D.DIMENSIONS]
DIMLBL = {d["key"]: d for d in D.DIMENSIONS}


def r1(x, nd=1):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return None
    return round(float(x), nd)


def param_parse(name):
    """Pull total / active parameters out of a model name when it states them."""
    tot = re.search(r"(\d+(?:\.\d+)?)\s*[xX×]\s*(\d+(?:\.\d+)?)\s*B", name)
    if tot:
        return float(tot.group(1)) * float(tot.group(2)), None
    tot = re.search(r"(\d+(?:\.\d+)?)\s*B", name)
    act = re.search(r"[A-](\d+(?:\.\d+)?)\s*B", name)
    act_e = re.search(r"E(\d+(?:\.\d+)?)\s*B", name)
    total = float(tot.group(1)) if tot else None
    active = float(act.group(1)) if act else None
    if act_e and total and act_e.group(1) != str(total):
        pass
    return total, active


PARAMS_OVERRIDE = {
    "qwen4-35b-a3b": (35.0, 3.0),
    "claude-mythos-5-1": (None, None),
}


def union_modality(field_value, evidence_value):
    """Structured metadata wins on *adding* modalities; evidence fills the gaps.

    A model with vision benchmarks is multimodal whether or not its name says so, and a
    model whose vendor card says "text, image" keeps that even if it has no vision run.
    """
    order = ["text", "image", "video", "audio"]
    got = set()
    for v in (field_value, evidence_value):
        if not v:
            continue
        got |= {x.strip() for x in str(v).replace("+", ";").split(";") if x.strip()}
    if not got:
        return "text"
    return " + ".join(sorted(got, key=lambda x: order.index(x) if x in order else 99))


def modality_from_evidence(ev, dims):
    """Infer input modalities from the benchmark families actually reported."""
    vis = {"mmmupro", "mmmu", "charxiv", "mathvision", "parsebench", "screenspot", "erqa", "ocr"}
    vid = {"videommmu", "videomme", "mlvu", "videoindex", "videoqa"}
    fams = set(ev.fam.dropna())
    v = bool(fams & vis)
    vd = bool(fams & vid)
    if vd:
        return "text + image + video"
    if v:
        return "text + image"
    return "text"


def main():
    s = pd.read_csv(f"{CUR}/scores_long.csv")
    ms = pd.read_csv(f"{CUR}/manual_scores.csv")
    s = pd.concat([s, ms[["model", "benchmark", "score"]]], ignore_index=True)
    bench = pd.read_csv(f"{CUR}/bm_bench.csv")
    Dm = pd.read_csv(f"{CUR}/dim_scores_imp.csv")
    fit = np.load(f"{CUR}/panel_fit.npz")
    meta = json.load(open(f"{CUR}/bench_meta.json"))
    raw_models = {m["canonicalModelKey"]: m for m in json.load(open(f"{RAW}/models.json"))["items"]}
    raw_benches = {b["benchmarkKey"]: b for b in json.load(open(f"{RAW}/benchmarks.json"))["items"]}
    import manual_scores as MS
    man = MS.MODELS
    pricing = {p["canonicalModelKey"]: p for p in json.load(open(f"{RAW}/pricing.json"))["items"]}
    speed = {p["canonicalModelKey"]: p for p in json.load(open(f"{RAW}/speed.json"))["items"]}
    # structured, maintained metadata layer (analysis/08_meta.py → data/curated/model_meta.csv)
    MM = {}
    try:
        mm_df = pd.read_csv(f"{CUR}/model_meta.csv")
        MM = {r["id"]: {k: (None if pd.isna(v) else v) for k, v in r.items()} for r in mm_df.to_dict("records")}
        print(f"model_meta.csv: {len(MM)} rows")
    except FileNotFoundError:
        print("model_meta.csv missing — falling back to name parsing (run analysis/08_meta.py)")

    models = sorted(Dm.model.unique())
    mi = {m: i for i, m in enumerate(models)}
    dims = DIMS

    # ---------------- evidence rows (model, benchmark, raw score)
    fam_of = {b: D.M[b][1] for b in meta if b in D.M}
    dim_of = {b: D.M[b][0] for b in meta if b in D.M}
    ev = s[s.benchmark.isin(dim_of)].copy()
    ev["fam"] = ev.benchmark.map(fam_of)
    ev["dim"] = ev.benchmark.map(dim_of)
    ev = ev[ev.model.isin(mi)]

    # ---------------- model metadata
    breadth = Dm.assign(d=Dm["info"] > 0.5).groupby("model").d.sum()
    level = Dm.groupby("model").level_score.first()
    gen = breadth[breadth >= 5].index
    rank = level[level.index.isin(gen)].rank(ascending=False, method="min")
    rank_all = level.rank(ascending=False, method="min")
    nb = ev.groupby("model").benchmark.nunique()

    # provider/name-derived palette from 09_colors.py (identity colours; the browser
    # repairs separation inside the displayed set -- see displayColors() in app.js)
    COL = {}
    cp = Path(CUR) / "model_colors.csv"
    if cp.exists():
        cdf = pd.read_csv(cp)
        COL = {r["id"]: r for r in cdf.to_dict("records")}
        print(f"model_colors.csv: {len(COL)} rows")
    else:
        print("WARN: model_colors.csv missing -- run analysis/09_colors.py")

    model_rows = []
    for m in models:
        rm = raw_models.get(m, {})
        pr = pricing.get(m, {})
        sp = speed.get(m, {})
        mm = man.get(m, {})
        met = MM.get(m, {})
        name = met.get("name") or rm.get("model") or mm.get("model") or m
        creator = rm.get("creator") or mm.get("creator") or "?"
        tot, act = param_parse(name)
        if m == "qwen4-35b-a3b":
            tot, act = 35.0, 3.0
        if mm.get("modality"):
            pass
        if m in PARAMS_OVERRIDE:
            tot, act = PARAMS_OVERRIDE[m]
        sub = ev[ev.model == m]
        model_rows.append(dict(
            id=m, name=name, creator=creator,
            open=int(met.get("open_weight")) if met.get("open_weight") is not None
                 else (1 if (rm.get("sourceType") == "Open Weight" or m == "qwen4-35b-a3b") else 0),
            release=met.get("release_date") or rm.get("releaseDate") or mm.get("releaseDate"),
            ctx=int(met["ctx_tokens"]) if met.get("ctx_tokens") else (int(rm.get("contextWindowTokens") or 0) or mm.get("contextWindowTokens")),
            pin=r1(met.get("price_in_usd_per_mtok"), 3) if met.get("price_in_usd_per_mtok") is not None else (r1(pr.get("inputPrice"), 3) or mm.get("inputPrice")),
            pout=r1(met.get("price_out_usd_per_mtok"), 3) if met.get("price_out_usd_per_mtok") is not None else (r1(pr.get("outputPrice"), 3) or mm.get("outputPrice")),
            priceTier=met.get("price_tier") or "",
            tps=r1(met.get("speed_tps"), 0) if met.get("speed_tps") is not None else r1(sp.get("tokensPerSecond"), 0),
            ttft=r1(met.get("ttft_s"), 2) if met.get("ttft_s") is not None else r1(sp.get("ttft"), 2),
            modality=union_modality(met.get("modality_in"), modality_from_evidence(sub, dims)),
            pTot=r1(met.get("params_total_b"), 2) if met.get("params_total_b") is not None else tot,
            pAct=r1(met.get("params_active_b"), 2) if met.get("params_active_b") is not None else act,
            pSrc=met.get("params_source") or "unknown",
            lic=met.get("license") or "",
            licSrc=met.get("license_source") or "",
            family=met.get("family_key") or "",
            level=r1(level.get(m)), rank=int(rank.get(m)) if np.isfinite(rank.get(m, np.nan)) else None,
            nGen=int(len(gen)), rankAll=int(rank_all.get(m)) if np.isfinite(rank_all.get(m, np.nan)) else None,
            breadth=int(breadth.get(m, 0)), nBench=int(nb.get(m, 0)),
            bl=r1(rm.get("displayScore")), blRank=rm.get("overallRank"),
            colD=(COL.get(m) or {}).get("dark"),
            colL=(COL.get(m) or {}).get("light"),
            cL=round(float(COL[m]["L"]), 4) if m in COL else None,
            ca=round(float(COL[m]["a"]), 4) if m in COL else None,
            cb=round(float(COL[m]["b"]), 4) if m in COL else None,
            cAnchor=(COL.get(m) or {}).get("anchor"),
        ))

    # ---------------- dimension scores
    scores = {}
    mod = {m["id"]: m.get("modality") or "" for m in model_rows}
    cov = Dm.assign(d=Dm["info"] > 0.5).groupby("model")["d"].sum().to_dict()
    for m in models:
        row = {}
        moda = mod.get(m, "")
        for _, r in Dm[Dm.model == m].iterrows():
            info = float(r["info"])
            tier = 2 if info >= 1.0 else (1 if info > 0 else 0)
            # a capability the model structurally cannot have is not "untested"
            if r["dim"] == "vision" and "image" not in moda:
                tier = -1
            if r["dim"] == "video" and "video" not in moda:
                tier = -1
            sd = float(r["sd"])
            if tier == 0:   # an extrapolated level is less certain the less the model was measured
                sd = float(np.hypot(sd, 0.08 * max(0, 4 - cov.get(m, 0))))
            sc = float(r["score"])
            row[r["dim"]] = [r1(sc), r1(sc - 1.28 * sd * 15.5), r1(sc + 1.28 * sd * 15.5), tier,
                             r1(info, 2), r1(r["delta"], 3), r1(sd, 3)]
        scores[m] = row

    # ---------------- benchmarks
    bidx = {b: i for i, b in enumerate(sorted(set(ev.benchmark)))}
    bmeta = []
    for b, i in sorted(bidx.items(), key=lambda kv: kv[1]):
        mt = meta.get(b, {})
        bm = bench[bench.benchmark == b]
        rb = raw_benches.get(b, {})
        bmeta.append(dict(k=b, name=mt.get("name", b), dim=dim_of.get(b),
                          fam=fam_of.get(b),
                          n=int(bm.n.iloc[0]) if len(bm) else 0,
                          a=r1(bm.a.iloc[0], 2) if len(bm) else 0,
                          kind=bm.kind.iloc[0] if len(bm) else None,
                          lo=1 if mt.get("lowerIsBetter") else 0,
                          desc=(mt.get("desc") or "")[:300],
                          url=rb.get("paperUrl") or rb.get("url"),
                          paper=rb.get("paperTitle") or rb.get("authors"),
                          year=rb.get("year"), tasks=str(rb.get("tasks") or "")[:120],
                          fmt=rb.get("format"), diff=rb.get("difficulty")))

    # per-benchmark publisher/source for provenance display
    src = {}
    for m, rm in raw_models.items():
        for cat, bl in (rm.get("benchmarkSources") or {}).items():
            for bk, v in (bl or {}).items():
                if bk not in src:
                    src[bk] = dict(pub=v.get("publisher"), url=v.get("benchmarkUrl") or v.get("url"))
    for b in bmeta:
        sx = src.get(b["k"], {})
        b["pub"] = sx.get("pub")
        b["url"] = b["url"] or sx.get("url")

    evrows = [[mi[m], bidx[b], r1(sc, 1)] for m, b, sc in
              zip(ev.model, ev.benchmark, ev.score)]

    # ---------------- correlations & reliability
    piv = Dm.pivot(index="model", columns="dim", values="est")
    winfo = Dm.pivot(index="model", columns="dim", values="info")
    good = (winfo >= 1.0).sum(1) >= 8
    corr = piv[good].corr().round(2)
    corrm = [[r1(corr.loc[a, b], 2) for b in dims] for a in dims]
    resid = piv[good].sub(piv[good].mean(axis=1), axis=0)
    rc = resid.corr().round(2)
    corrmr = [[r1(rc.loc[a, b], 2) for b in dims] for a in dims]
    ncorr = int(good.sum())

    # split-half reliability of dimension scores (odd/even families) -> report only
    fam = fit["cell_dim"]

    # family inventory per dimension
    famlist = {}
    for b, i in bidx.items():
        f = fam_of.get(b)
        if not f:
            continue
        famlist.setdefault(dim_of[b], {}).setdefault(f, []).append(b)
    famsum = []
    for d in dims:
        for f, bs in sorted(famlist.get(d, {}).items()):
            sub = bench[bench.benchmark.isin(bs)]
            famsum.append(dict(dim=d, fam=f, n=int(sub.n.max()) if len(sub) else 0,
                               a=r1(sub.a.mean(), 2) if len(sub) else None,
                               benches=[meta.get(x, {}).get("name", x) for x in bs]))
    famsum = pd.DataFrame(famsum).sort_values(["dim", "n"], ascending=[True, False])

    # ---------------- presets
    lvl = {m["id"]: (m["level"] or 0) for m in model_rows}

    def by(ids):
        return sorted([i for i in ids if i in mi], key=lambda x: -lvl[x])

    frontier = ["gpt-6-2-astra", "claude-fable-5-2", "gemini-4-carbon", "gemini-4-neon",
                "gpt-6-2-sol", "claude-opus-5-5", "grok-4-6", "deepseek-v4-1-flash",
                "qwen4-max", "kimi-3-1-pro", "glm-5-3", "mimo-v2-6-pro"]
    efficient = ["qwen4-35b-a3b", "qwen3-8-flash-next", "qwen3-8-27b", "gemma-4-31b",
                 "gemma-4-26b-a4b", "glm-5-3-flash", "minimax-m3-1-flash", "claude-haiku-5-5",
                 "gemini-3-8-flash", "gpt-oss-120b"]
    small = ["gemma-4-12b", "gemma-4-26b-a4b", "gemma-4-e4b", "qwen3-8-27b", "qwen3-6-35b-a3b",
             "nemotron-3-super-100b", "gpt-oss-20b", "llama-4-maverick", "phi-4",
             "qwen4-35b-a3b"]
    qwenfam = [m for m in models if m.startswith("qwen") and (lvl[m] or 0) > 50]
    fn = {m["id"]: m for m in model_rows}
    presets = {
        "frontier": [m for m in by(frontier) if fn[m]["breadth"] >= 5][:6],
        "efficient": [m for m in by(efficient) if fn[m]["breadth"] >= 5][:6],
        "small": [m for m in by(small) if fn[m]["breadth"] >= 4][:6],
        "qwen": by([m for m in qwenfam if fn[m]["breadth"] >= 4])[:6],
        "open": by([m["id"] for m in sorted(model_rows, key=lambda x: -(x["level"] or 0))
                    if m["open"] and m["breadth"] >= 7])[:6],
    }
    presets["qwen4"] = by(["qwen4-35b-a3b", "qwen3-8-27b", "qwen3-8-flash-next",
                           "qwen3-6-35b-a3b", "qwen4-max", "qwen3-8-max"])[:6]

    payload = dict(
        meta=dict(
            generated="2026-12-04",
            nModels=len(models), nBenchmarks=len(bidx), nScores=len(evrows),
            nRawBenchmarks=int(s.benchmark.nunique()),
            scale="50 + 15.5 x latent capability (0-100, fixed reference set of "
                  f"{len(models)} models)",
            sources=["BenchLM.ai bulk dataset (CC BY-NC 4.0, retrieved 2026-12-03)",
                     "Artificial Analysis (via BenchLM)", "Vals AI (via BenchLM)",
                     "Epoch AI, Kaggle arenas, METR (via BenchLM)",
                     "Qwen4-35B-A3B launch chart (vendor) hand-transcribed"],
        ),
        dims=[dict(key=d, label=DIMLBL[d]["label"], short=DIMLBL[d]["short"],
                   blurb=DIMLBL[d]["blurb"],
                   nDirect=int((winfo[d] >= 1.0).sum()),
                   nAny=int((winfo[d] > 0).sum())) for d in dims],
        models=model_rows,
        scores=scores,
        benchmarks=bmeta,
        evidence=evrows,
        corr=dict(dims=dims, m=corrm, mr=corrmr, n=ncorr),
        families=famsum.to_dict("records"),
        presets=presets,
    )
    with open(OUT_JSON, "w") as f:
        json.dump(payload, f)
    js = "window.ATLAS=" + json.dumps(payload, separators=(",", ":")) + ";\n"
    with open(OUT_JS, "w") as f:
        f.write(js)
    print(f"wrote {OUT_JS} ({len(js)/1e6:.2f} MB), {OUT_JSON}")
    print(f"models {len(model_rows)}, benchmarks {len(bidx)}, evidence {len(evrows)}")
    print("presets:", {k: len(v) for k, v in presets.items()})


if __name__ == "__main__":
    main()
