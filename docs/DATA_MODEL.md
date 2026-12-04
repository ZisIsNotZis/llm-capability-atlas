# Data model

Everything the atlas knows lives in two layers: **raw** (what upstream published, untouched)
and **curated** (typed, derived, regenerable). Nothing in the dashboard is read from prose.

Units used everywhere unless the column says otherwise:

| quantity | unit |
|---|---|
| θ (level), δ (deviation) | latent logit units, population N(0,1) |
| level, axis score, `lo`, `hi`, `sd` | the 0–100 display scale, `50 + 15.5·θ` |
| raw benchmark score | whatever the benchmark publishes (%, Elo, pass@1, score) |
| price | USD per million tokens |
| context | tokens (integer) |
| speed | output tokens/second; `ttft_s` in seconds |
| parameters | billions (`35` = 35 B) |

## 1. Raw — `data/raw/`

Written only by `update.py`. Never edited by hand. Attribution: **BenchLM.ai bulk export,
CC BY-NC 4.0**; `data/raw/manifest.json` records the sha256, size and `items` count of each
file at retrieval time, and `data/raw/_ingest/state.json` records what this machine last
ingested. Superseded copies are archived to `data/raw/_archive/<YYYY-MM-DD>/`.

| file | rows | what it is |
|---|---|---|
| `models.json` | 1055 | one record per model: id, name, creator, `sourceType` (Proprietary / Open Weight), `reasoningType`, `releaseDate`, `contextWindowTokens`, `displayScore`, `overallRank`, `nBenchmarks`, `familyKey`, `variantType`, `homepageUrl`, scores[] |
| `benchmarks.json` | 980 | one record per benchmark: id, name, category, `description`, `paperUrl`, `paperTitle`, `year`, `tasks`, `format`, `difficulty`, `url` |
| `pricing.json` | 952 | `inputPrice`, `outputPrice`, `cachedInputPrice`, `contextWindowTokens`, `priceTier` |
| `speed.json` | 174 | `tokensPerSecond`, `ttft` (seconds), provider |
| `leaderboard.json` | 216 | BenchLM's own composite ranking (a *validation target*, never an input) |
| `comparisons.json` | 400 | head-to-head matchup records (unused so far) |
| `price-index.json`, `stats.json`, `manifest.json` | 27 / 37 / 10 | site-level aggregates and the integrity manifest |

Known upstream quirks, worth remembering before "fixing" a number: parameter counts are not
published at all (they are parsed from model names by `08_meta.py`), `contextWindowTokens` is
`0` for some models that do have a context window, and a handful of `familyKey`s group
different tiers together.

## 2. Curation — `data/curated/`

Hand-maintained (small, reviewable, diff-friendly):

| file | rows | role |
|---|---|---|
| `meta_manual.csv` | 1 | **the human/agent override layer** — metadata for models the parser cannot resolve; wins over everything else. Schema in `.agents/skills/atlas-update/SKILL.md` |
| `manual_scores.csv` | 9 | launch-day scores not yet in the bulk feed: `model,benchmark,score,harness` |

Derived by the pipeline (never edit; regenerated every run):

| file | rows | produced by | contents |
|---|---|---|---|
| `models.csv` | 350 | `01_matrix.py` | BenchLM model records that survived the LLM filters, ≥ 4 scores |
| `scores_long.csv` | 9200 | `01_matrix.py` | the analysis matrix in long form: `model,benchmark,score,category` (one row per measured cell) |
| `bench_meta.json` | 529 | `01_matrix.py` | per-benchmark metadata used for scoring: name, dimension, family, score range, transform kind |
| `bench_inventory.json` | 462 | `01_matrix.py` | benchmark coverage audit (how many models, which were excluded and why) |
| `bm_bench.csv` | 281 | `01_matrix.py` | benchmark × parameter table (`b_j` difficulty, `a_j` discrimination, `n`) |
| `model_meta.csv` | 351 | `08_meta.py` | **the typed metadata table** — see schema below |
| `theta.csv` | 351 | `04_panel.py` | fitted level θ per model (one row per model) |
| `theta_hat.csv` | 7364 | `04_panel.py` | predicted cell values and per-cell residuals |
| `dim_theta.csv` | 3990 | `04_panel.py` | δ per model × dimension as fitted (no imputation) |
| `fam_theta.csv` | 5486 | `04_panel.py` | family-level offsets (which instruments disagree) |
| `dim_scores.csv` | 4914 | `05_impute.py` | model × dimension scores before imputation |
| `dim_scores_imp.csv` | 4914 | `05_impute.py` | **the scored grid**: `model,dim,theta,delta,est,score,lo,hi,sd,info,tier,level_score` |
| `impute_validation.csv` | 14 | `05_impute.py` | blind cross-axis validation per dimension (`n,r,rmse_pred,rmse_zero`) |
| `panel_fit.npz` | — | `04_panel.py` | the fitted item parameters (numpy archive) |
| `theta.npy` | — | `04_panel.py` | θ vector in fit order |

### `model_meta.csv` — the structured metadata layer

351 rows × 31 columns, one row per model, every non-score fact in its own typed column:

```
id, name, creator, family_key, variant_type, release_date, source_type, open_weight,
reasoning_type, params_total_b, params_active_b, params_source, ctx_tokens, ctx_raw_text,
price_in_usd_per_mtok, price_out_usd_per_mtok, price_cached_in_usd_per_mtok, price_tier,
price_source, speed_tps, ttft_s, speed_source, license, license_source, modality_in,
modality_source, homepage_url, notes, updated_at, price_in, price_out
```

Precedence per field: `meta_manual.csv` → bulk file → deterministic derivation, and the
`*_source` column records which one won (`vendor`, `benchlm-pricing`, `creator-default`,
`proprietary`, `unknown`, …). Coverage at the 2026-12-04 snapshot: params 105/351 (246
deliberately unknown — the vendor never published them), context 338, price 243, speed 160,
licence 294. `modality_in` is documented input modalities only, ordered
`text;image;video;audio`, and is unioned with what the score evidence implies.

### `dim_scores_imp.csv` — what the dashboard plots

`tier` is the honesty field:

| tier | meaning | share of grid |
|---|---|---|
| `2` | measured — ≥ 2 independent benchmark families scored this model on this axis | 2299 / 4914 |
| `1` | partial — a single family, so cross-instrument disagreement is unknown | 293 / 4914 |
| `0` | inferred — no direct evidence, imputed from the model's level and its other axes | 2322 / 4914 |
| `-1` | not supported — the model's modality cannot do this at all (video for a text-only model) | not a score |

`info` is Fisher-like information (how much direct evidence the estimate rests on), `sd` the
half-width driver of the 80 % band, `lo`/`hi` the band itself.

## 3. Payload — `data/atlas_export.json` and `dashboard/atlas_data.js`

`05_export.py` writes both from the curated layer; `06_build.py` inlines the JS into
`dashboard/atlas.html` and `docs/index.html`.

```
meta      {models:351, benchmarks:275, scores:8105, corrN:142, dims:14, ...}
dims[]    {key, label, short, blurb, nDirect, nAny}
models[]  {id, name, creator, open, release, ctx, pin, pout, tps, ttft, modality,
           pTot, pAct, pSrc, priceTier, lic, licSrc, family, level, rank, nGen,
           rankAll, breadth, nBench, blRank}
scores{}  id -> dim -> [score, lo, hi, tier, info, delta, sd]
benchmarks[] {k, name, dim, fam, n, a, kind, lo, desc, url, paper, year, tasks, fmt, diff}
evidence[]   [modelIdx, benchIdx, rawScore]           (8105 rows, the drill-down)
corr{}    {dims, m (raw correlation), mr (level removed), n}
families[] {dim, fam, n, a, benches}
presets{} frontier | efficient | small | qwen | open | qwen4
```

## 4. Licensing and reuse

BenchLM.ai's export is **CC BY-NC 4.0**, so everything derived from it here
(`scores_long.csv`, `panel_fit.npz`, `model_meta.csv`, the payload, the dashboard) inherits
**non-commercial** terms and must credit "Data from BenchLM.ai". Code in `analysis/`,
`dashboard/` and `update.py` is yours to relicense; the numbers are not. Vendor launch scores
transcribed by hand are facts, attributed in `analysis/manual_scores.py` with their source URL.
