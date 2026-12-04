# LLM Capability Atlas

An interactive, evidence-derived capability comparison of 351 LLMs — from 8 B local models to
December-2026 frontier systems — on 14 capability axes that were *derived from* 8,105 benchmark
scores rather than hand-picked one-per-field.

**Live: <https://zisisnotzis.github.io/llm-capability-atlas/>** — or open `docs/index.html`
(= `dashboard/atlas.html`) directly: one file, 0.74 MB, no network, no build step, works from
`file://`. English / 中文 switch in the header.

![Radar view](docs/screenshot.png)

## What it gives you

- **Radar** across 14 axes (knowledge, reasoning, math, code, SWE, agentic, research, work,
  instruction adherence, long context, vision, video, multilingual, creative), any mix of up to
  8 models, three rendering modes: *absolute* (true 0–100 scores), *window* (one shared
  min–max zoom, so near-identical polygons become readable, ordering unchanged), *profile*
  (deviation from the model's own level — the only shape that is intrinsic to a model).
- **Honest evidence tiers on every cell**: measured (≥ 2 independent benchmark families),
  partial (one family), inferred (no direct evidence — imputed from the model's level and its
  other axes), or *not supported* (a text-only model has no video score, which is different from
  having no video measurement). Inferred axes draw as dashed lines; an optional 80 % band shows
  the uncertainty, which is wide exactly where evidence is thin (only ~5 % of the grid is
  measured).
- **Drill-down**: click any axis or table cell to see the underlying benchmark results — raw
  score, rank within the benchmark, benchmark median, discrimination, and a source link — plus
  the model's typed metadata (params total/active, context, price, licence, release date,
  modalities, speed).
- **Axis correlations** (raw and with each model's overall level removed), **cost & efficiency**
  scatter, and a **Method & caveats** tab that states what the scores can and cannot tell you.
- Presets: frontier, efficient, small/local, Qwen family, top open-weight. No limit on how
  many models are plotted; the radar legend column scrolls.

## Method in one paragraph

Scores are not averaged. Every published result is mapped to a dimension and to a benchmark
*family* (so three variants of one instrument cannot triple-count), then all of it is fitted
with a single graded-response panel model,
`y_ij = b_j + a_j·(θ_i + δ_i,dim(j)) + ε`, where θ is a model's general level, δ its
dimension-specific deviation, and `b_j`/`a_j` each benchmark's difficulty and discrimination.
That decomposition is what makes cross-benchmark comparison possible at all: a hard benchmark
scored by 4 models is not evidence that those 4 models are worse. Missing cells are then filled
from the model's other axes (cross-axis ridge on residualised levels, validated blind), and
everything is placed on a fixed scale, `50 + 15.5·θ`, where 50 is the population median and
85 is frontier. Validation: 8 % cell hold-out r = 0.92, whole model×axis blocks r = 0.89,
Spearman 0.90 against the Artificial Analysis Intelligence Index, which never entered the fit.

## Findings worth knowing before you read the chart

- **Level dominates; profile is a hint.** Raw axis scores correlate 0.92 on average — these
  models are mostly good at everything in proportion. After removing each model's level, mean
  correlation drops to −0.06, but the deviations themselves only replicate at ~0.12 split-half
  reliability (0.27–0.38 for knowledge, vision, video). Differences under ~5 points on a single
  axis are noise.
- **Qwen4-35B-A3B is the efficiency story of the snapshot**: 63.9, #51 of 264 general-purpose
  models and #14 open-weight — within a few points of Claude Haiku 5.5 (67.8) and Gemini 3.8
  Flash (67.4), ahead of the whole Qwen3.x generation (59.6–63.3), at 35 B total / 3 B active,
  1 M context and $0.06/$0.48 per million tokens. Its profile is *agentic and professional-work* leaning (+3.5, +2.1) and
  knowledge-light (−3.2), which is the expected signature of a mixture-of-experts model tuned
  for tool use.
- **Open weights trail by about one generation, not by an order of magnitude.** Best open model
  Kimi K3.1 Pro (71.4) sits mid-way between the frontier (86.1) and the best cheap closed models.
- **Price buys level, imperfectly.** Across 2026 releases the correlation between log price and
  level is 0.61 — strong, but the value leaders (MiMo-V2.6-Flash, DeepSeek V4 Flash, Claude
  Haiku 5.5, GPT-6 Luna) deliver 58–68 points at $0.28–0.60 per million output tokens.
- **Historical models score low by construction.** The scale is calibrated to 2026 benchmark
  difficulty: GPT-4 Turbo reads 25, Claude 3.5 Sonnet 37, o3 53. That is benchmark inflation,
  not a claim those models were weak in their own year.

## Updating

```bash
python update.py --check   # what changed upstream (manifest + hashes, no writes)
python update.py           # fetch, rebuild, validate   (~3 min)
```

`update.py` handles the machine-readable half (BenchLM.ai bulk export, sha256-verified, archived,
deduplicated). Prose-only facts — a brand-new model's parameter count, licence, or launch-chart
scores — are the agent half, specified in
[`.agents/skills/atlas-update/SKILL.md`](.agents/skills/atlas-update/SKILL.md) (any agent
framework can read it; it is a checklist, not code).

## Layout

```
dashboard/   index.html style.css app.js i18n.js atlas_data.js  →  atlas.html (self-contained)
docs/        index.html (deployed site) DATA_MODEL.md MAINTENANCE.md screenshot.png
analysis/    dimensions.py 01_matrix 04_panel 05_impute 05_export 06_build 07_validate 08_meta 09_colors
data/raw/    BenchLM.ai bulk export as retrieved + manifest + archive of superseded copies
data/curated/ typed metadata (model_meta.csv), analysis matrices, tiered scores, validation
REPORT.md    the written analysis: coverage, method, findings, limitations
update.py    the scripted refresh path
```

- [`REPORT.md`](REPORT.md) — full writeup, including the parts that are unflattering.
- [`docs/DATA_MODEL.md`](docs/DATA_MODEL.md) — every file, column, unit and evidence tier.
- [`docs/MAINTENANCE.md`](docs/MAINTENANCE.md) — pipeline order, verification thresholds, what
  breaks.

## Data provenance and licence

Benchmark data: **BenchLM.ai bulk export, CC BY-NC 4.0**, retrieved 2026-12-04. Derived data
here inherits the non-commercial terms and the attribution requirement ("Data from BenchLM.ai").
Vendor launch scores were transcribed by hand with their sources recorded in
`analysis/manual_scores.py`. Independent validation target: Artificial Analysis Intelligence
Index (not redistributed, referenced only). Code is provided as-is for research and discussion.

## Limitations

Population-relative scale, ~5 % measured grid with the rest inferred, thin-profile reliability
(low), benchmark contamination and harness differences absorbed into `b_j` rather than removed,
and parameter counts that the upstream source does not publish at all. The dashboard's
Method tab and `REPORT.md` §6 spell these out; the short version is that **levels are solid,
shapes are hypotheses**.
