# Maintenance

How the atlas is assembled, how to refresh it, and what breaks when.

```
                 ┌──────────────────────────────┐
  BenchLM.ai ───▶│ data/raw/*.json              │  update.py (urllib, sha256, archive)
  (bulk export)  │ models, benchmarks, pricing, │
                 │ speed, leaderboard, manifest │
                 └──────────────┬───────────────┘
                                │ 01_matrix.py     filters → scores_long.csv, bench_meta.json
    prose sources ─────────────▶│ 08_meta.py       → model_meta.csv  (typed metadata, 31 cols)
    (launch cards,              │ manual_scores.py → manual_scores.csv (launch-day rows)
     model cards)               │ 04_panel.py      → theta.csv, bm_bench.csv, dim_theta.csv
                                │ 05_impute.py     → dim_scores_imp.csv (measured/inferred grid)
                                │ 05_export.py     → data/atlas_export.json + dashboard/atlas_data.js
                                │ 06_build.py      → dashboard/atlas.html, docs/index.html
                                │ 07_validate.py   → holdout / reliability / plausibility report
                                ▼
                       dashboard/atlas.html  (0.74 MB, no network at runtime)
```

Every stage is a plain script with no arguments. Order matters: `08_meta.py` needs
`models.csv` from `01_matrix.py`, `09_colors.py` needs it too, `manual_scores.py` appends to what
`01_matrix.py` wrote, and `05_impute.py` needs `panel_fit.npz` from `04_panel.py`. `update.py` runs them in order —
prefer it over calling scripts by hand.

Colours are regenerated, not hand-picked: `09_colors.py` maps each model into OKLab from its
provider's brand hue, orders families inside a provider by textual similarity, and writes both a
dark and a light rendering. The browser then separates the ≤ 9 models actually plotted
(`repairColors()` in `dashboard/app.js`). Adding a model therefore never requires touching a
colour by hand; adding a *provider* means adding one line to `BRAND` in `analysis/09_colors.py`.

## Two update paths

**Scripted (no judgement, ~3 min).** `python update.py`. Downloads whatever BenchLM changed
(hash-verified against its manifest, so unchanged files are skipped rather than re-diffed),
archives the superseded copies, rebuilds and validates. This is the routine path: it catches
new benchmark results and newly ingested models automatically.

**Agent (judgement, 20–40 min).** `.agents/skills/atlas-update/SKILL.md`. Covers what no
crawler can: a model released this morning with only a launch chart, its parameter count,
whether it is Apache-2.0 or a community licence, and whether a dated checkpoint is a new tier.
The agent writes to `data/curated/meta_manual.csv` and `analysis/manual_scores.py`, then runs
`python update.py --offline` to rebuild from disk.

Suggested cadence: scripted weekly, agent-driven after any frontier or notable open-weight
release. Both are idempotent — running twice changes nothing, and a hash-identical refetch
writes no archive.

## Deploy

The site is one self-contained HTML file, so hosting needs no build service:

```
python update.py            # rebuild + validate
git add -A && git commit -m "data: update to 2026-12-11 snapshot (+3 models)"
git push
```

GitHub Pages serves `/docs` on the default branch; `06_build.py` writes
`docs/index.html`, so the deployed page is always exactly what `dashboard/atlas.html` shows.
No JS bundler, no CDN, no analytics, works offline from `file://`.

## Verification

`07_validate.py` is the test suite. It prints the numbers quoted in `REPORT.md` and in the
dashboard's Method tab, so a run that changes them is a change worth understanding:

| check | healthy value (2026-12-04) |
|---|---|
| matrix shape / density | 351 × 281, 0.082, 267 scored benchmarks |
| in-sample RMSE | ~0.48 latent units (sd(y) 1.82) |
| 8 % cell hold-out | rmse ~0.75, r ~0.92 |
| block hold-out (whole model × axis hidden) | r ~0.89 — equals the level-only baseline by construction |
| Spearman vs AA Intelligence Index | ~0.90 (never used in the fit) |
| split-half reliability of δ | ~0.12 — weak, and reported as such |
| imputation tiers | ~{measured 2300, partial 290, inferred 2300} |

`update.py --check` is the cheap smoke test (manifest only, no writes). `python update.py`
returns 2 on a fetch failure and 3 on a pipeline failure, so it is CI-able as-is.

## Things that will bite

- **Shrink guard.** A file whose `items` count drops >15 % aborts the rebuild. In practice this
  means upstream changed its schema or a partial export; look at the manifest diff before
  `--force`.
- **A new model with fewer than 4 scores is ignored.** That is deliberate (see the threshold
  note in `REPORT.md`), but it means a brand-new release may sit in `models.json` and not in the
  dashboard until enough benchmarks land.
- **Parameter counts are the weakest field.** BenchLM does not publish them; `08_meta.py`
  parses names against a whitelist (`KNOWN_PARAMS`) with the *last* `(\d+)B(-A\d+B)` match, and
  246 of 351 models stay blank. Fill them in `meta_manual.csv` when you have a source.
- **Scale drift.** Levels are relative to the fitted population (`50 + 15.5·θ`). Adding models
  moves the reference slightly; that is expected. Changing `SCALE`, `TAU` or the dimension list
  invalidates every historical number and the report text — do it deliberately, in its own
  commit, and update `REPORT.md` in the same commit.
- **The split-half reliability of δ is genuinely low (~0.12).** Axis ordering is a hypothesis,
  not a finding. If a future data push makes it materially better, say so in `REPORT.md`;
  do not quietly reword the caveat.

## Changing the analysis

- *Add a benchmark*: add it to the map in `analysis/dimensions.py` as
  `"benchKey": ("dimension", "family")`, run `01_matrix.py`. Family names matter — two variants
  of one instrument must share a family or they double-count.
- *Add or split a dimension*: edit `DIMS` in `analysis/dimensions.py`, then re-run the whole
  pipeline and re-read `07_validate.py`: a dimension whose δ split-half reliability is ≈ 0 is
  not yet a dimension. The dashboard picks up `dims[]` from the payload automatically, but
  `REPORT.md`'s axis table and the Method card need editing by hand.
- *Change the imputation*: `05_impute.py` is cross-axis ridge regression on residualized
  levels; `impute_validation.csv` tells you whether a change helped (watch `rmse_pred` against
  `rmse_zero`, the "just use the level" baseline).
