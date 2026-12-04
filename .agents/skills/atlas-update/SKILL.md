---
name: atlas-update
description: Refresh the LLM Capability Atlas (351 models × 14 evidence-derived capability axes) from upstream bulk data and from prose sources that only an agent can read. Use when the user asks to update the atlas, add newly released models, refresh benchmark scores, extend model metadata (parameters, context, price, licence, modality), or re-run the pipeline behind dashboard/atlas.html.
---

# atlas-update

Two layers of updating. Layer 1 is a script and needs no judgement. Layer 2 is prose —
launch cards, model cards, pricing pages — and is where an agent earns its keep.

Do layer 1 first: it changes the data the layer-2 decisions are based on.

```
cd /home/z/lmRadar
python update.py --check      # what upstream changed (no writes, ~2 s)
python update.py              # fetch + rebuild + validate (2–4 min)
```

`update.py` downloads the BenchLM.ai bulk feed (manifest with per-file sha256), archives
changed files under `data/raw/_archive/<date>/`, skips unchanged files (that is the dedup),
then runs `01_matrix → 08_meta → 09_colors → manual_scores → 04_panel → 05_impute → 05_export →
06_build → 07_validate`. It refuses to rebuild if a file shrank by more than 15 %
(override with `--force`) — that guard has caught real upstream breakage, so investigate
before overriding.

After it finishes, read the tail of the output: the model count, the imputation tier
counts, the export line (`351 models, 275 benchmarks, 8105 evidence`) and the validation
block. Anything that moves by more than a couple of percent is worth a look.

## Step 1 — find out what is actually new

The bulk feed already contains most releases, often before the vendor blog is indexed.
What it does *not* contain is a model that is too new for anyone to have benchmarked it,
and it never contains launch-day numbers the aggregators have not ingested yet.

Compare the feed against reality:

```
PYTHONPATH=analysis .venv/bin/python -c "
import pandas as pd
m = pd.read_csv('data/curated/models.csv')
print(len(m)); print(m.releaseDate.max())
print(m.sort_values('releaseDate').tail(25)[['model','creator','releaseDate','nBenchmarks']].to_string(index=False))"
```

Then check, in roughly this order of signal:

- `https://benchlm.ai/models` and `https://benchlm.ai/data` — coverage, `nBenchmarks` per model
- `https://artificialanalysis.ai/` — independent runs, reasoning-effort settings, price/speed
- vendor release blogs and model cards on Hugging Face (`huggingface.co/<org>`) — params, context, licence, launch chart
- `https://epoch.ai/`, `https://metr.org/`, `https://arena.ai/` — capability and horizon evidence

Record what you find before you write it: model id, vendor, date, and the URL you took each
number from. A number whose source you cannot name does not go in.

Alias resolution matters more than it looks. `Qwen4-35B-A3B`, `qwen4-35b-a3b` and
`Qwen/Qwen4-35B-A3B` are one model; a dated checkpoint (`DeepSeek-V4.1-Flash-1017`) is the
latest checkpoint of an existing tier, not a new row. BenchLM normalises this in
`canonicalModelKey`; if a name arrives that does not match an existing key, decide
deliberately whether it is a new tier or a rename, and say which in the commit message.

## Step 2 — metadata for new models (`data/curated/meta_manual.csv`)

Only facts a vendor states, or that are unambiguous from the model card. Empty is correct
and honest; a guess is not. Header:

```
id,name,creator,params_total_b,params_active_b,params_source,ctx_tokens,price_in,price_out,open_weight,license,modality_in,notes
```

- `id` — must match the model key used in `data/curated/scores_long.csv` / `models.csv`
- `params_total_b` / `params_active_b` — billions; active = per-token active for MoE, blank for dense
- `params_source` — `vendor` (stated in the card/blog) or `estimate` (name-derived; do not use here)
- `ctx_tokens` — integer tokens, not "1M"
- `price_in` / `price_out` — USD per million tokens, as published
- `open_weight` — `1` / `0`
- `license` — `Apache-2.0`, `MIT`, `Gemma Terms of Use`, `Llama Community License`, …
- `modality_in` — `text;image;video;audio` (input modalities only, ordered text,image,video,audio)

`08_meta.py` applies this file *after* parsing names and *before* falling back to
creator defaults, so a row here always wins. Everything ends up typed in
`data/curated/model_meta.csv` (one row per model, 31 columns, `*_source` per field) and then
in the dashboard payload. See `docs/DATA_MODEL.md`.

## Step 3 — launch scores (`analysis/manual_scores.py`)

Only for a model that BenchLM has not scored yet, and only for benchmark keys that already
exist in `analysis/dimensions.py`:

```
cd /home/z/lmRadar && PYTHONPATH=analysis .venv/bin/python -c "
import dimensions as D; print(D.M['deepSwe'], D.M['terminalBench41'])"   # (dim, family)
```

Append `(model, benchmark, score, harness note)` tuples to `SCORES`. The harness note is part
of the datum, not decoration: `Terminal-Bench 4.1` with `reasoning_effort=high` is not the
same measurement as `Terminal-Bench 4.1` default.

Before adding, check for duplicates — a pair that is already in `data/curated/scores_long.csv`
is dropped with a warning, and BenchLM's version wins. Sanity-check the transcription the way
this repo did for Qwen3.8-27B: if the vendor chart overlaps keys BenchLM already stores,
several values should reproduce *exactly*. If they do not, the chart is a different harness
and the numbers belong in a comment, not in the matrix.

## Step 4 — verify, then fix the prose

```
python update.py --offline        # rebuild without touching the network
```

Expect exit 0 and, for the current data: 351 models, 275 benchmarks, ~8.1 k evidence rows,
tiers ≈ {inferred 2322, partial 293, measured 2299}, cell-hold-out r ≈ 0.92, block-hold-out
r ≈ 0.89, AA-Index Spearman ≈ 0.90. Sanity-check the model you just added:

```
PYTHONPATH=analysis .venv/bin/python -c "
import json; d=json.load(open('data/atlas_export.json'))
m=[x for x in d['models'] if x['id']=='<new-id>'][0]
print({k:m[k] for k in ('level','rank','nGen','breadth','nBench','lic','pTot','pAct','ctx','pout','modality')})"
```

A new frontier model landing below an older flagship is a red flag; a new small model landing
mid-pack is not. Then refresh the numbers that quote the dataset — `REPORT.md` (coverage
table, findings, the Qwen section), the stat block and Method card in
`dashboard/index.html`, and any prose in `README.md` that states counts.

## Step 5 — commit

One commit per update, message `data: update to <YYYY-MM-DD> snapshot (+N models)`, with the
`update.py` run summary and anything you changed by hand in the body. Never hand-edit
generated CSVs (`model_meta.csv`, `dim_scores_imp.csv`, `scores_long.csv`, `theta.csv`,
`impute_validation.csv`, `atlas_data.js`, `atlas.html`) — they are overwritten on the next run.

## Invariants — do not "improve" these casually

- **Scale.** `SCALE = 50 + 15.5·θ` with θ ≈ N(0,1) over the fitted population. 50 = median of
  the current 351 models, 85 ≈ frontier. Changing it silently invalidates every historical
  comparison and the report.
- **Threshold.** A model needs ≥ 4 ingested scores to receive a level; below that it is noise.
  Lowering it again changes the population median and therefore every score.
- **Dimensions.** 14 axes in `analysis/dimensions.py`, each with an explicit
  benchmark → `(dimension, family)` map. Families exist to stop one instrument (or three
  variants of it) from dominating a dimension. Aggregate indices (AA Intelligence Index, Vals,
  BenchLM composite, LiveBench mean) are excluded from the fit and used only for validation.
- **No fabrication.** Missing parameter counts, unknown licences and unsupported modalities are
  left empty or marked `unknown`; the UI renders that as "not supported" or "inferred", and the
  report's limitations section depends on it being true.
