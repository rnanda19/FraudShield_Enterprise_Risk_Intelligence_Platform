# 0003 - Downstream reads saved results; nothing recomputes

- Status: accepted · Date: 2026-09-13 · Extended 2026-12-29 to the website and README

## Context
When a dashboard, a PDF and a README each recompute or retype a number, they drift apart.

## Decision
Notebooks 01-09 write JSON results to `reports/nbN_results/`. Notebooks 10-13, `scripts/build_site.py` (website and
README results block) and the MCP tools only read those files. A missing prerequisite stops with its name, never a
substitute value.

## Consequences
One re-run updates every format. CI fails when the website or README no longer match the saved results.
