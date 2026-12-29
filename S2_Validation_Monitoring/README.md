# FraudShield S2 - Validation and monitoring

Two-gate validation, drift monitoring, serving consistency and stress testing (notebooks 02-05).

**Verdict:** VALIDATED WITH OPEN DRIFT ALERTS · **7 of 9 documented thresholds met** · [▶ live report](https://rnanda19.github.io/FraudShield_Enterprise_Risk_Intelligence_Platform/S2_Validation_Monitoring/reports/html/S2_Executive_Report.html)

Structural checks pass (5 of 5), fold PR-AUC is stable (std 0.0180), the API reproduces the model exactly (0.0 difference on 500 rows) and p95 latency is 0.82 ms. Feature and score drift alerts are open on the early-vs-late proxy (max PSI 1.43 on V1); only about 48 hours of data exist, so this is a disclosed limitation.

| Folder | Contents |
|---|---|
| `config/` | `S2_policy.json` - the documented thresholds this stage is scored against, with citations |
| `artifacts/` | `S2_summary.json` (KPIs + scorecard + feed hash) and `SOURCES.md` - the saved results it reads |
| `docs/` | `S2_model_card.md` |
| `models/` | pointer to the champion model (one model serves all stages) |
| `notebooks/` | pointer to [`02`](../notebooks/), [`03`](../notebooks/), [`04`](../notebooks/), [`05`](../notebooks/) in the top-level `notebooks/` folder |
| `reports/` | Word, Excel, PowerPoint, PDF, HTML, Power BI pack and charts - [reports/README.md](reports/README.md) |

Notebooks and their saved results stay in `notebooks/` and `reports/nbN_results/` so every existing link, the Prefect flow and the tests keep working; this folder maps to them (see `PROJECT_STRUCTURE.md`).
