# Superseded first-run documents (kept for provenance)

These three files were written by hand on 13 September 2026 from the **first** execution of notebook 01. Notebook 01
was then re-run end-to-end, and every published report (notebooks 10-13), the model card, the README and the website
use the results of that final run in `reports/nb1_results/nb1_final_results.json`.

The figures in these files are therefore **out of date** and must not be quoted:

| Figure | In these files (first run) | Current result (final run) |
|---|---|---|
| Precision / recall | 69.64% / 82.52% | 69.51% / 82.93% |
| Savings vs no model | €199,450.76 | €199,995.35 (≈ $231.8K) |
| Frauds missed / false alarms | 86 / 177 | 84 / 179 |
| p99 latency | 2.27 ms (earlier measurement) | 0.97 ms (notebook 04, in-process) |
| Model tier | Tier 1 (initial assumption) | Tier 2 (notebook 06 rubric) |

They are excluded from the website and from `scripts/check_report_consistency.py`, which checks every current report
against the saved results.
