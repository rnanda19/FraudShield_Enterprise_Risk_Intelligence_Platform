# FraudShield S1 - Model build

Champion selection, cost-optimal threshold and financial impact (notebook 01).

**Verdict:** CHAMPION SELECTED - benchmark precision difference open · **3 of 4 documented thresholds met** · [▶ live report](https://rnanda19.github.io/FraudShield_Enterprise_Risk_Intelligence_Platform/S1_Model_Build/reports/html/S1_Executive_Report.html)

CatBoost won a 5-model screen and 5-fold cross-validation (CV PR-AUC 0.848; out-of-time PR-AUC 0.769). At the cost-optimal threshold 0.0443 it catches 408 of 492 frauds with 179 false alarms (precision 69.5%, recall 82.9%); savings vs no model €200.0K ≈ $231.8K.

| Folder | Contents |
|---|---|
| `config/` | `S1_policy.json` - the documented thresholds this stage is scored against, with citations |
| `artifacts/` | `S1_summary.json` (KPIs + scorecard + feed hash) and `SOURCES.md` - the saved results it reads |
| `docs/` | `S1_model_card.md` |
| `models/` | pointer to the champion model (one model serves all stages) |
| `notebooks/` | pointer to [`01`](../notebooks/) in the top-level `notebooks/` folder |
| `reports/` | Word, Excel, PowerPoint, PDF, HTML, Power BI pack and charts - [reports/README.md](reports/README.md) |

Notebooks and their saved results stay in `notebooks/` and `reports/nbN_results/` so every existing link, the Prefect flow and the tests keep working; this folder maps to them (see `PROJECT_STRUCTURE.md`).
