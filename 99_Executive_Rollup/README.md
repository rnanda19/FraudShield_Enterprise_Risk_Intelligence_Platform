# 99 - Executive roll-up

Combines the four stages into one executive package. It **reads only the four stage roll-up feeds in `artifacts/` and recomputes nothing**; a test checks every roll-up figure equals the stage's own.

**17 of 24 documented thresholds met** · CONDITIONAL - 17 OF 24 DOCUMENTED THRESHOLDS MET; HUMAN SIGN-OFF PENDING

Built by `python scripts/build_reports.py` (the roll-up script; run after any notebook re-run).

| Format | Content |
|---|---|
| `reports/word/` | Executive report: stages, open items, every stage KPI, SMART recommendations, Appendix A |
| `reports/excel/` | Dashboard, recommendations, data source and every table with filters and native charts |
| `reports/powerpoint/` | Executive deck with the data source on every slide |
| `reports/pdf/` | Executive report in PDF |
| `reports/html/` | Offline interactive dashboard: stage and status filters, search, light/dark theme |
| `reports/powerbi/` | Empty `.pbix` placeholder, star-schema CSV tables and a build guide |
| `reports/charts/` | Charts used in the reports |

The original notebook 11/12 executive roll-up (PDF, deck, scorecard, Word) stays at `reports/nb11_results/` and `reports/nb12_results/`.
