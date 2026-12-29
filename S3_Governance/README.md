# FraudShield S3 - Governance

Materiality tiering, BCBS 239 data governance, oversight and sign-off (notebooks 06-09).

**Verdict:** SIGN-OFF PACKAGE READY - HUMAN APPROVAL PENDING · **5 of 9 documented thresholds met** · [▶ live report](https://rnanda19.github.io/FraudShield_Enterprise_Risk_Intelligence_Platform/S3_Governance/reports/html/S3_Executive_Report.html)

Materiality tier 2 (Moderate materiality -- proportionate, standard oversight). The data-quality gate passes (6 of 6 checks) and all 6 BCBS 239 principle groups are mapped. The four-tier sign-off package shows 21 of 30 checks pass; every approval field is blank for a named human approver.

| Folder | Contents |
|---|---|
| `config/` | `S3_policy.json` - the documented thresholds this stage is scored against, with citations |
| `artifacts/` | `S3_summary.json` (KPIs + scorecard + feed hash) and `SOURCES.md` - the saved results it reads |
| `docs/` | `S3_model_card.md` |
| `models/` | pointer to the champion model (one model serves all stages) |
| `notebooks/` | pointer to [`06`](../notebooks/), [`07`](../notebooks/), [`08`](../notebooks/), [`09`](../notebooks/) in the top-level `notebooks/` folder |
| `reports/` | Word, Excel, PowerPoint, PDF, HTML, Power BI pack and charts - [reports/README.md](reports/README.md) |

Notebooks and their saved results stay in `notebooks/` and `reports/nbN_results/` so every existing link, the Prefect flow and the tests keep working; this folder maps to them (see `PROJECT_STRUCTURE.md`).
