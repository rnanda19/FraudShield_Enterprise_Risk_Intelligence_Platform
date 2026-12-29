# Roadmap

## Done

| Area | Status | Evidence |
|---|---|---|
| End-to-end model build | ✅ | Notebook 01 on all 284,807 transactions: CatBoost champion, CV PR-AUC 0.848, out-of-time 0.769 |
| Sourced cost assumptions | ✅ | Missed-fraud multiplier 4.41 (LexisNexis) and false-decline cost 9.2% (Aite-Novarica/Statista) drive the threshold |
| Adversarial red-team | ✅ | Notebook 02 perturbation and boundary-search tests on the real champion; also in the test suite |
| Validation, monitoring, stress, tiering, BCBS 239, oversight | ✅ | Notebooks 02-08 |
| Governance dry-run | ✅ | Notebook 09: 21 of 30 checks pass; every human decision field left blank |
| Executive reporting | ✅ | Notebooks 10-13: two dashboards, PDF, PowerPoint, Excel, Word; website on GitHub Pages |
| Deployable service | ✅ | Secured API with SHAP, container health-checked in CI, Kubernetes manifests validated, signed release image |
| MLOps and agents | ✅ | MLflow registration, Prefect flow over 13 notebooks, MCP server with nine read-only tools |

## Next

| Area | What it needs |
|---|---|
| Cross-dataset generalisation | Re-train and score on a second real dataset (for example IEEE-CIS Fraud Detection) and compare |
| Hosted live endpoint | Deploy the release image (Render blueprint or a Kubernetes cluster) and publish the URL |
| Sustained monitoring | Months of real drift-history runs (`reports/nb3_results/drift_history.jsonl` is append-only) |
| Real approvals | Named approvers complete the sign-off package; then the registry alias can move to `champion` |
| External validation | Independent review of the model card and the published results |
