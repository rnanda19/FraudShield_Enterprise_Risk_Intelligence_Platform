# 0008 - One report feed per stage drives every report format

- Status: accepted · Date: 2026-12-30

## Context
FraudShield's notebooks 10-13 already produce executive reports, but each stage of the pipeline (build, validation
and monitoring, governance, reporting) had no pack of its own, and the formats were written by different notebooks.
Corporate Credit Risk IQ (same author) solved this with one feed per business problem (its ADR 0002).

## Decision
FraudShield is one model, so its four stages are the units. `src/reporting/feeds.py` builds one feed per stage and
one roll-up feed, reading **only** the saved results in `reports/nbN_results/`. `src/reporting/exec_report.py`
(vendored from Corporate Credit Risk IQ) renders Word, Excel, PowerPoint, PDF, offline interactive HTML and a Power
BI pack from each feed. Every format prints the feed's SHA-256 ("same truth"). The roll-up reads only the four stage
roll-up feeds. Because no criteria were pre-registered, each stage is scored against **documented thresholds** -
thresholds already written in the code, notebooks or docs, each cited.

## Consequences
Changing a number means re-running the notebook, then `python scripts/build_reports.py`; reports are never edited by
hand. `scripts/build_reports.py --check`, `scripts/check_report_consistency.py` and the tests fail when a feed, a
format, the roll-up or the README disagree. Notebooks and their outputs stay in place, so old links keep working.
