# LLM Capability Atlas — report

A 14-axis capability comparison of **351 models** (1,055 in the source dataset) on **275 benchmarks**
(8,105 individual scores), built from public benchmark data and one fitted latent scale, delivered as
a self-contained interactive dashboard (`dashboard/atlas.html`).

Live at **https://zisisnotzis.github.io/llm-capability-atlas/** (repository:
`ZisIsNotZis/llm-capability-atlas`). Everything here is reproducible: `python update.py` refetches
and rebuilds, or `python update.py --offline` rebuilds from the data on disk. Raw data is kept in
`data/raw/`, curated and typed tables in `data/curated/`, and the analysis runs
`01_matrix.py` → `08_meta.py` → `09_colors.py` → `manual_scores.py` → `04_panel.py` → `05_impute.py` →
`05_export.py` → `06_build.py` → `07_validate.py`.

---

## 1. What was collected

| source | what | volume |
|---|---|---|
| BenchLM.ai bulk dataset (retrieved 2026‑12‑03, CC BY‑NC 4.0) | per-row scores with provenance (Artificial Analysis, Vals AI, Epoch AI, Kaggle arenas, METR, vendor reports), model metadata, benchmark descriptions, pricing, speed | 1,055 models / 980 benchmarks → filtered to **351 LLMs / 529 benchmarks / 9,200 rows** |
| Alibaba Qwen4‑35B‑A3B launch chart | 9 hand-transcribed scores (the model is too new for the aggregators) | 9 rows (`data/curated/manual_scores.csv`) |
| Aggregator indices (AA Intelligence Index, Vals index, BenchLM composite, LiveBench mean) | **excluded from the fit**, kept only as an independent validation target | 177 models |

Coverage after cleaning — 351 models × 275 benchmarks, 8,105 scores (5.2 % dense). The inclusion
threshold was lowered from 8 to **4 measured benchmarks** so that older/famous checkpoints
(Claude 3.5 Sonnet, GPT‑4.5, Llama 3.1 405B, Grok 2/3, MiMo‑V2.6‑Pro, Amazon Ergo, Step 5, LongCat‑2.5 …)
enter the comparison; the imputer supplies their remaining axes and their intervals widen accordingly:

| axis | models with direct evidence | axis | models with direct evidence |
|---|---|---|---|
| Knowledge | 302 | Instruction following | 201 |
| Agentic tool use | 278 | Software engineering | 212 |
| Scientific reasoning | 236 | Mathematics | 164 |
| Work automation | 179 | Long context | 215 |
| Algorithmic coding | 180 | Vision | 109 |
| Creativity | 104 | Information discovery | 74 |
| Multilingual | 24 | Video | 21 |

**166 models have evidence on ≥8 axes** (59 on ≥11); 142 are fully measured on ≥8, which is the set
used for the correlation analysis. Small/local models are the thinnest
(Gemma‑4‑12B: 10 axes but only 23 benchmarks; Qwen4‑35B‑A3B: 5 axes / 9 benchmarks).

## 2. Capability dimensions and scoring

**Axes were derived from the evidence, not declared up front.** 275 benchmark keys were mapped onto
14 axes, then iterated: benchmarks whose scores moved together were merged (e.g. SWE‑Bench Verified,
SWE‑Bench Pro, Multi‑SWE and DeepSWE into one *SWE* family; AA and Vals runs of GPQA into one
instrument), and axes that were empirically indistinguishable were collapsed. Terminal‑Bench stays
as *Agentic tool use* rather than being split into "planning/coding/tool use", because its scores are
almost perfectly predicted by a single factor. The final set: **Knowledge, Scientific reasoning,
Mathematics, Algorithmic coding, Software engineering, Agentic tool use, Information discovery,
Work automation, Instruction following, Long context, Vision, Video, Multilingual, Creativity.**
A benchmark contributes to exactly one axis; mirrors of the same evaluation are collapsed into
*families* and down-weighted so one ability cannot be counted five times.

**The scale.** Percentages are logit-transformed, ranks probit-transformed (no ceiling compression).
A two-parameter item-response panel is fitted by alternating least squares:

```
y_ij = b_j + a_j · (θ_i + δ_i,dim(j)) + ε
```

θ = overall capability, δ = per-model per-axis deviation (shrinkage prior τ = 0.34),
a_j = per-benchmark discrimination, b_j = benchmark offset absorbing difficulty *and* harness
differences (vendors over-report; AA runs at lower reasoning effort etc. land in b_j).
Displayed score = `50 + 15.5·θ`, so 50 is the median of the reference population and the field
spans ≈20–90. Scores are **population-relative ability**, not "% of tasks solved".

**Estimating unmeasured axes.** For a missing axis, δ is predicted from the model's *measured*
deviations by a population-level cross-axis ridge regression, then pooled with its own level; if
nothing is measured the level alone is used. Every cell carries a tier: ● measured, ◐ partial
(one instrument family), ○ inferred, × not supported by the modality (a text-only model gets no
Vision score — that is a capability limit, not missing data). Inferred cells get a ±4–7 pt interval
that widens for thinly-measured models.

**Validation (all in `analysis/07_validate.py`, `05_impute.py`):**

| check | result |
|---|---|
| in-sample RMSE | 0.48 logit units vs sd(y) = 1.82 — in-sample understates the real error, use the rows below |
| 8 % held-out cells | RMSE 0.75 logit units (≈ 12 score points), r = 0.92 |
| whole model × axis blocks held out | r = 0.89 (equivalent to the level-only baseline: a masked axis cannot be recovered from itself) |
| Spearman vs AA Intelligence Index (never used in the fit, n=177) | **0.90** |
| blind cross-axis prediction of a held-out model's δ | error cut ~70 % vs assuming the level (median r 0.83; RMSE 0.10–0.17 vs 0.14–0.47) |
| split-half reliability of axis deviations | 0.12 mean over axes — knowledge 0.27, vision 0.38, video 0.34, SWE 0.16, instruct 0.17; reasoning, long-context, multilingual ≈ 0 |
| withheld-block test (hide a whole axis) | panel alone degrades to level-only; the cross-axis imputer is what recovers it |

The last two rows are the honest bad news, quantified below.

## 3. Findings

**One general factor dominates.** Mean pairwise correlation of axis scores is **r = 0.92**. A model
that is good at mathematics is good at SWE, tool use and long context. After removing each model's
own level, mean residual correlation is ≈0 (r = −0.06): the remaining profile structure is real but
small — axis deviations have a posterior sd of ≈0.27 logit units ≈ 4 scale points. **Absolute radar
shapes therefore nest** (the strongest model's polygon contains the weaker one's). The dashboard
therefore has three radar modes: **Absolute** (0–100, honest but visually nested), **Window**
(default — one shared min–max zoom of every plotted value, with labelled rings, so lines separate
without distorting any axis), and **Profile ±** (deviations magnified 6×).
Practical reading: a single-axis difference under ~5 points is noise; a consistent pattern across
three or more axes is not.

**Frontier, December 2026.** GPT‑6.2 Astra 86.1, Gemini 4 Neon 85.0, Claude Mythos 5.2 84.0 (2 axes
only), Claude Fable 5.2 83.6, Gemini 4 Carbon 83.3, GPT‑6.2 Sol 82.3, GPT‑6 Astra 80.0, GPT‑6.1 Sol
79.4, Claude Opus 5.5 78.9, Gemini 4 Hydrogen 78.5, Gemini 4 Argon 77.8, GPT‑6.1 Terra 76.5.
The top of the field is separated by less than 8 points — narrower than the uncertainty on any
single axis, so "which is best" is benchmark-choice dependent, not a fact.

**Open weights lag by ~15 points at the top, not by tier.** Best open-weight model: Kimi K3.1 Pro at
71.4, then Amazon Ergo 70.8, Step 5 Preview 68.3, LongCat‑2.5 67.5, Kimi K3 67.2, MiMo‑V2.6‑Pro 66.5,
Ling 3.1 Flash ~65.5, DeepSeek V4.1 Flash ~64.9. Mean level: closed 55.7 vs open 44.8 (n=183) — but
that mixes a long tail of small open models, so the top-of-family gap is the meaningful number.

**Money buys capability only loosely.** Across all 154 priced models corr(log output price, level) =
**0.36**; within 2026 releases only (n=112) it is **0.61** — the gap is explained by old models that
are both cheap and weak (GPT‑4 Turbo $10 → 25.1). Cheap models still sit far above the frontier
curve: MiMo‑V2.6‑Flash 62.9 at $0.28/M, DeepSeek V4 Flash 0731 58.1 at $0.28/M, Claude Haiku 5.5 67.8
at $0.50/M, GPT‑6 Luna 59.4 at $0.50/M, MiniMax M3.1 Flash 62.6 at $0.60/M. A 3B-active MoE now scores within ~4 points of a $20/M frontier
model from two generations ago.

**Profiles differ in interpretable ways.** Widest profiles among well-measured models: Sarvam 105B
(37 pts spread — multilingual/math ≫ long context; treat with caution, one instrument per weak axis),
Mercury 2.5 (agent +16, long context +8 ≫ work −17, reasoning −12), GPT‑6.1 Sol (math +21, reasoning
+11 ≫ long context −11, instruction following −9), Claude Fable 5.2 (math/reasoning ≫ long context).
These are the kind of trade-offs a single leaderboard number hides — and they are the reason the
radar exists.

**Older checkpoints read low, by construction.** The scale is 2026‑relative: Claude 3.5 Sonnet 36.6,
GPT‑4.5 41.0, o3 52.6, Claude Sonnet 4.5 50.4, Opus 4.8 65.6. That is ≈2 logit units of benchmark
inflation over two years, not a claim that those models got worse; the dashboard shows release dates
and a *thin data* badge so vintage is not mistaken for weakness.

**Small local models.** Best ≤40B total: Qwen4‑35B‑A3B 63.9, Qwen3.8‑27B 59.6 (dense),
Qwen3.6‑27B 54.6, Ornith‑1.0‑35B 54.5, Pokee‑Isaac 28B 54.5, Gemma 4 31B ~49, Gemma 4 26B‑A4B ~42,
Gemma 4 12B ~37.
The gap between the best local model and the best frontier model (~23 points) is about the gap
between two frontier generations.

## 4. Where Qwen4‑35B‑A3B sits

| | |
|---|---|
| level | **63.9** (population median 50) |
| rank | **#51 of 264** general-purpose models; #64 of 351 including specialists and older checkpoints |
| open-weight rank | **#14 of 183** |
| size / price | 35B total, 3B active, 1M context, $0.06/$0.48 per M in/out, Apache‑2.0 |
| evidence | 5 axes, 9 benchmarks (all measured, none inferred for those axes) |
| strengths | Agentic tool use **+3.5**, Work automation **+2.1** |
| weaknesses | Knowledge **−3.2**, Vision **−1.5**, SWE **−0.8** |
| nearest neighbours | Mistral Large 4 (63.8), Sakana Fugu (63.8), Qwen3.8‑Flash‑Next (63.3), GLM‑5.2 (63.2) |

It lands in the "efficient mid-tier" band: 3.9 points below Claude Haiku 5.5 (67.8), 3.5 below
Gemini 3.8 Flash (67.4), 6.2 below Qwen4 Max (70.1), 7.5 below the best open-weight model
(Kimi K3.1 Pro 71.4) and 22.2 below the frontier leader (GPT‑6.2 Astra 86.1). Its profile is the
interesting part: *within its own radar* Agentic tool use (+3.5) is the strongest axis and Knowledge
(−3.2) the weakest, i.e. it is a tool-using agent model rather than a knowledge model. For
agentic/terminal workloads it overperforms its rank; for closed-book knowledge and vision it
underperforms it. (Stronger cheap agent specialists exist — Mercury 2.5 is +16 points on Agent at
$0.15/M — but they pay for it on every other axis.)

Caveat: 9 benchmarks is thin. Its level has a ±3 pt interval and its profile is measured on only
5 of 14 axes; the flat axes in its radar are inferred, not absent.

## 5. Using the dashboard

`dashboard/atlas.html` is one file — open it in a browser, no server needed.

- **Left sidebar** (collapsible via ☰ / key `b`): **one** model list, not two. Plotted models are
  pinned to the top of the same list with a colour rail and a tick; everything else follows by
  level. Search is order-free and punctuation-blind — "flash qwen" finds *Qwen3.8-Flash-Next*,
  "qwen38" and "alibaba flash" find it too, and results put whole-query name matches first — and
  it filters the list (plotted rows included); clicking a row ticks/untickets it —
  there is no cap on how many models are plotted, the legend column scrolls instead — and
  **hovering any row, ticked or not, previews that model in the radar**, so a model can be
  inspected without changing the selection. The list scrolls inside the sidebar, which keeps the
  radar-mode buttons, the two evidence toggles and the presets permanently in view.
- **Legend column** to the right of the circle: one row per plotted model, sorted by level, with
  its colour, score and a remove button; hovering a row previews it, clicking opens its evidence.
  It absorbs the horizontal space a wide screen has to spare, so the circle itself can be sized
  from the viewport (it is laid out from its container, not a fixed viewBox) and the opening view
  is the largest radar the window can hold. Nothing is hard-coded: the opening cast is the three
  strongest models with at least eight measured axes, recomputed from whatever dataset is loaded.
- **Radar**: Absolute / Window / Profile ± modes, "show estimated axes" (dashed) and "show 80 %
  uncertainty band" toggles (the band is a soft halo between the low and high polygon, not a
  second dashed outline, so it reads as uncertainty rather than as another series). Click an axis label for the dimension drill-down, a point for the
  evidence drawer (every benchmark behind that cell: raw score, rank, population median, n,
  discrimination, source link, plus the family inventory and model metadata).
- **All models**: sortable table with a 14-segment mini profile per row (bright = measured,
  faint = inferred) and release dates.
- **Axis correlations**: raw vs level-removed correlation matrices, with the independence ranking.
- **Cost & efficiency**: level vs price / speed / context, highlighting value leaders.
- **Method & caveats**: the formulas, tiers and limitations in-page, as a responsive card grid
  (no fixed measure — the prose wraps to the width of the card, and the caveat list runs in two
  columns on wide screens).
- **Colour** is an encoding, not decoration: every model inherits its provider's brand hue
  (Anthropic clay, OpenAI green, DeepSeek blue, Alibaba violet, Google blue, NVIDIA green,
  Mistral orange …), ordered inside the provider by name-family, so textually similar models get
  similar shades (see `analysis/09_colors.py`). That global palette cannot also guarantee
  perceptual separation — 351 colours, hundreds of pairs below ΔE 3 — so the models actually
  plotted are separated at draw time by a deterministic ladder of lightness/hue steps
  (`repairColors()` in `app.js`), and the same model keeps the same colour in the table, the
  scatter and the legend.
- Light/dark switch (◐, key `t`), remembered in `localStorage`; hash URLs
  (`#radar?theme=dark`, `#radar?d=agent:qwen4-35b-a3b`) are shareable and were used for the
  screenshots in this build.
- **English / 中文 switch** (EN / 中, key `l`): the UI, Method tab, tooltips and draw-table
  labels translate in place (`dashboard/i18n.js`, dictionary + regex rules applied to rendered
  text nodes, so switching back and forth is lossless); benchmark names, model names and
  vendor-published descriptions stay in their original English, because translating the name of
  an instrument would make it unverifiable. `?lang=zh` and `localStorage` persist the choice.

### Keeping it current

Two layers, because most of what an update needs is machine-readable and a small part is not.

| layer | mechanism | what it covers |
|---|---|---|
| scripted | `python update.py` | the BenchLM.ai bulk export: manifest with per-file sha256, so unchanged files are skipped rather than re-diffed; changed files are archived to `data/raw/_archive/<date>/` before being replaced; a >15 % shrink in any file aborts the rebuild (that guard catches upstream schema breaks); then the full pipeline runs and `07_validate.py` prints the numbers in §2 |
| agent | `.agents/skills/atlas-update/SKILL.md` | the prose-only facts: a model released this morning with only a launch chart, its parameter count, whether it is Apache-2.0 or a community licence, whether a dated checkpoint is a new tier. The agent writes `data/curated/meta_manual.csv` (metadata overrides) and `analysis/manual_scores.py` (launch scores), then rebuilds with `--offline` |

Metadata is typed rather than prose: `data/curated/model_meta.csv` carries 351 rows × 31 columns
(parameters total/active, context tokens, input/output prices, licence, modalities, speed,
release date, family) with a `*_source` column per field recording whether the value came from the
vendor, from the bulk feed, from a creator default, or is unknown — 246 of 351 parameter counts are
deliberately blank because no source publishes them. `docs/DATA_MODEL.md` documents every file and
unit; `docs/MAINTENANCE.md` documents the pipeline, the verification thresholds and the failure
modes.

## 6. Limitations

- **Scale is relative.** 50 = median of this 351-model population. Not comparable to AA, Vals,
  BenchLM or any other index, and adding models later shifts the reference only through the
  population median, not by rescaling.
- **Profile signal is weak relative to level.** Split-half reliability of axis deviations is 0.12
  (0.27–0.38 for knowledge, vision and video; ≈ 0 for reasoning, long-context and multilingual), and
  only ~5 % of the grid is measured at all. τ tuned on hold-out also prefers heavier shrinkage than
  we display. Treat single-axis differences under ~5 points as noise, and read the profile view as a
  hypothesis about a model's shape rather than a finding.
- **b_j absorbs harness differences, not all of them.** Same benchmark, different scaffolding
  (agent harness, reasoning effort, tool budget) still leaves residual disagreement; where a vendor
  and an independent run exist they are separate families, which reduces but does not remove this.
- **Uneven coverage.** Knowledge/agentic axes have ~300 models; multilingual has 24 and video 21, so
  those axes' offsets are shakier and their inferred values less trustworthy (multilingual imputation
  r 0.72, video shows no measurable gain).
- **Thin-coverage models.** GPT‑6 Cyber (4 benchmarks, 1 axis) and Claude Mythos 5.2 (5 benchmarks,
  2 axes) have headline levels with wide intervals; they are badged *specialist* and excluded from
  rankings of general-purpose models.
- **Metadata is incomplete.** Prices exist for 154 models, speed for ~170, parameter counts for 68
  (BenchLM does not carry them; only a few were transcribed, and name-parsed counts are unreliable —
  e.g. Nemotron 3.5 Bolt is listed as 74B total / 9B active). The cost/efficiency view is therefore
  biased toward models with published pricing.
- **Not a benchmark run.** Every number is a report of someone else's evaluation, cleaned and
  rescaled — errors in the sources are inherited.

## 7. Files

```
data/raw/            models.json, benchmarks.json, pricing.json, speed.json (BenchLM bulk)
data/curated/        scores_long.csv, models.csv, manual_scores.csv, bench_meta.json,
                     panel_fit.npz, dim_scores.csv, dim_scores_imp.csv, impute_validation.csv
analysis/            dimensions.py, 01_matrix.py, 08_meta.py, 09_colors.py, manual_scores.py, 04_panel.py,
                     05_impute.py, 05_export.py, 06_build.py, 07_validate.py
dashboard/           atlas.html (self-contained, open it directly), index.html, app.js, style.css
                     (UI: radar/all-models/correlations/cost/method tabs, light–dark switch, three
                     radar modes, collapsible sidebar, evidence drawer per axis, hash deep links)
data/atlas_export.json   the exact payload the dashboard renders
update.py            scripted refresh: fetch → archive → pipeline → validate
docs/                index.html (the deployed site), DATA_MODEL.md, MAINTENANCE.md
.agents/skills/atlas-update/SKILL.md   agent workflow for prose-only updates
```

Rebuild: `python update.py --offline` (or `python update.py` to also refetch).

Data attribution: benchmark scores from BenchLM.ai (CC BY‑NC 4.0), which aggregates Artificial
Analysis, Vals AI, Epoch AI, Kaggle arenas, METR and vendor reports; Qwen4‑35B‑A3B launch numbers
transcribed from Alibaba's release chart.
