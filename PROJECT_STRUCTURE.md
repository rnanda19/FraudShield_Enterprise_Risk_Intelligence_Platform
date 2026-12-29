# FraudShield - Project Structure

FraudShield is **one model** (CatBoost champion `fraud-champion-v1.0.0`) carried through a 13-notebook pipeline. The
Corporate Credit Risk IQ layout uses one folder per business problem; here the four pipeline **stages** are the
units. Notebooks and their saved results were **not moved** (the Prefect flow, the tests, the website and every
published link point at them), so each stage folder *maps* to them instead.

| Path | Purpose |
|---|---|
| `data/raw/` | `creditcard.csv` goes here (98 MB, not committed - see `README_DOWNLOAD_CSV.md`) |
| `notebooks/` | the 13 notebooks, `01` to `13` (`starters/` = superseded first draft) |
| `reports/nbN_results/` | each notebook's saved results - **the single source of truth** - plus its original reports |
| `S1_Model_Build/` | stage 1 = notebook 01 |
| `S2_Validation_Monitoring/` | stage 2 = notebooks 02-05 |
| `S3_Governance/` | stage 3 = notebooks 06-09 |
| `S4_Executive_Reporting/` | stage 4 = notebooks 10-13 |
| `99_Executive_Rollup/` | roll-up feeds (`artifacts/<unit>_rollup.json`), roll-up summary and the roll-up in every format |
| `governance/` | model inventory, findings register, evidence ledger, data dictionary, provenance, policy changes, correction register, data-quality results, packages |
| `config/` | `pipeline_config.json`, `data_contract.json`, `dq_rules.json` |
| `src/reporting/` | `feeds.py` (per-stage feeds from saved results) and `exec_report.py` (Word/Excel/PowerPoint/PDF/HTML/Power BI, vendored from Corporate Credit Risk IQ) with `templates/` and `assets/` (ECharts) |
| `src/runtime/` | `nb_runtime.py`, `temp_monitor.py`, `temp_sources.py` - WARP limits and temperature monitor (copied from Corporate) |
| `src/` | model benchmark, cost-optimal threshold, drift monitoring, two-gate validation, adversarial tests, model card |
| `deployment/`, `deploy/` | FastAPI scoring service and model · Kubernetes and observability |
| `agents/`, `mlops/`, `orchestration/` | MCP server · MLflow registration · Prefect flow |
| `scripts/` | `build_reports.py`, `build_site.py`, `check_report_consistency.py`, smoke test, notebook checker |
| `docs/`, `tests/`, `.github/` | architecture, runbook, ADRs · tests · workflows |

## Inside each stage folder

| Sub-folder | Contents | Maps to |
|---|---|---|
| `README.md` | what the stage answers, verdict, thresholds met, live report link | - |
| `config/<S>_policy.json` | the documented thresholds the stage is scored against, each with `documented_in` | code/docs cited |
| `artifacts/<S>_summary.json`, `SOURCES.md` | KPIs, scorecard, feed SHA-256; list of saved results read | `reports/nbN_results/` |
| `docs/<S>_model_card.md` | stage model card | full card: `reports/nb2_results/model_card.md` |
| `models/README.md` | pointer | `reports/nb1_results/champion_model.pkl`, `deployment/model/` |
| `notebooks/README.md` | pointer | `notebooks/0N_*.ipynb` |
| `reports/{word,excel,powerpoint,pdf,html,powerbi,charts}/` + `reports/README.md` | the stage's report pack, every format linked live | built by `scripts/build_reports.py` |

## Stages
1. **S1 Model build** - champion selection, cost-optimal threshold, financial impact (notebook 01)
2. **S2 Validation and monitoring** - two-gate validation, drift, serving consistency and latency, stress tests (02-05)
3. **S3 Governance** - materiality tier, BCBS 239 data governance, oversight and inference logging, sign-off (06-09)
4. **S4 Executive reporting** - Command Center, roll-up PDF/deck/scorecard, Word report, world-class dashboard (10-13)

Rebuild after any notebook re-run: `python scripts/build_reports.py && python scripts/build_site.py &&
python scripts/check_report_consistency.py`.

GitHub Pages is served from the `main` branch root (`index.html`, `.nojekyll`), so every file above is live at
`https://rnanda19.github.io/FraudShield_Enterprise_Risk_Intelligence_Platform/<path>`; `404.html` redirects
case-mismatched paths.
