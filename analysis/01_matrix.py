"""Build the model x benchmark score matrix from the BenchLM static export.

Outputs:
  data/curated/models.csv      one row per model (metadata + coverage)
  data/curated/scores_long.csv model, benchmark, native score, category
  data/curated/bench_meta.json benchmark metadata (coverage, name, description)
"""
import json, csv, re, collections, os

RAW = "data/raw/"
OUT = "data/curated/"

NON_LLM_CREATORS = {"Fish Audio", "ElevenLabs", "Belebele authors", "TabFact authors",
                    "JudgeBench authors", "RAGTruth authors", "Louis et al."}
NON_LLM_PAT = re.compile(r"(embedding|reranker|asr|tts|whisper|reward|reward-model|"
                         r"stable-diffusion|flux|image-gen|video-gen|classifier)", re.I)

def main():
    models = json.load(open(RAW + "models.json"))["items"]
    bench = {b["benchmarkKey"]: b for b in json.load(open(RAW + "benchmarks.json"))["items"]}

    rows, keep = [], []
    for m in models:
        vt = (m.get("family") or {}).get("variantType") or ""
        if vt in ("decision-system", "benchmark-system", "judge"):
            continue
        if m["creator"] in NON_LLM_CREATORS:
            continue
        if NON_LLM_PAT.search(m["model"]):
            continue
        scores = m.get("benchmarks") or {}
        n = sum(len(d) for d in scores.values())
        if n < 4:   # 4 scores is enough to place a level; the imputer fills the rest
            continue
        keep.append(m)
        for cat, d in scores.items():
            for k, v in d.items():
                if isinstance(v, (int, float)):
                    rows.append((m["canonicalModelKey"], k, float(v), cat))

    # benchmark coverage
    cov = collections.Counter(r[1] for r in rows)
    ben = {}
    for k, c in cov.items():
        b = bench.get(k, {})
        ben[k] = dict(key=k, n=c, name=b.get("name", k), category=b.get("categoryLabel"),
                      catKey=b.get("category"), desc=b.get("description", ""),
                      fmt=b.get("format"), lowerIsBetter=bool(b.get("lowerIsBetter")),
                      year=b.get("year"), paperUrl=b.get("paperUrl"))

    os.makedirs(OUT, exist_ok=True)
    with open(OUT + "scores_long.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["model", "benchmark", "score", "category"]); w.writerows(rows)

    cols = ["canonicalModelKey", "model", "creator", "sourceType", "reasoningType",
            "releaseDate", "contextWindowTokens", "displayScore", "overallRank",
            "evidenceStatus", "nBenchmarks", "familyKey", "variantType"]
    with open(OUT + "models.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(cols)
        for m in keep:
            w.writerow([m["canonicalModelKey"], m["model"], m["creator"], m["sourceType"],
                        m["reasoningType"], m.get("releaseDate") or "",
                        m.get("contextWindowTokens") or 0, m.get("displayScore") or "",
                        m.get("overallRank") or "", m.get("evidenceStatus") or "",
                        sum(len(d) for d in (m.get("benchmarks") or {}).values()),
                        (m.get("family") or {}).get("familyKey"), (m.get("family") or {}).get("variantType")])
    json.dump(ben, open(OUT + "bench_meta.json", "w"), indent=1)
    print(f"models kept {len(keep)}, score rows {len(rows)}, benchmarks {len(ben)}")

if __name__ == "__main__":
    main()
