# Changelog

All notable changes, newest first. Releases follow semantic versioning from 1.1.0; the notebook entries below record
the original build, one verified milestone each.

## 1.3.0 - 2026-12-30 - Corporate Credit Risk IQ features
- The stage reports embed the ECharts library as a data URI, so code scanning no longer analyses the third-party
  minified library as page code (5 "prototype-polluting function" alerts inside ECharts, raised on #15).
- **Per-stage layout:** FraudShield is one model, so its four pipeline stages are the units - `S1_Model_Build`
  (notebook 01), `S2_Validation_Monitoring` (02-05), `S3_Governance` (06-09), `S4_Executive_Reporting` (10-13) - each
  with `README.md`, `config/` (policy), `artifacts/` (summary + sources), `docs/` (stage model card), `models/`,
  `notebooks/` and `reports/{word,excel,powerpoint,pdf,html,powerbi,charts}/`. Notebooks and saved results were not
  moved; `PROJECT_STRUCTURE.md` documents the mapping and every old link still works.
- **One feed -> every format** (ADR 0008): `src/reporting/feeds.py` builds one feed per stage from the saved results
  only; `src/reporting/exec_report.py` (vendored from Corporate Credit Risk IQ, credited) renders Word, Excel (filters
  + native charts), PowerPoint, PDF, offline interactive HTML (ECharts, filters, search, light/dark) and a Power BI
  pack (empty `.pbix` placeholder + CSV tables + build guide). Every format prints the feed's same-truth SHA-256.
- **Executive roll-up** in `99_Executive_Rollup/`: four `<unit>_rollup.json` feeds, the roll-up summary and the
  roll-up in every format; a test checks the roll-up equals the stages.
- **Documented-threshold scorecard:** 17 of 24 thresholds met (S1 3/4, S2 7/9, S3 5/9, S4 2/2). FraudShield never
  pre-registered criteria, so each threshold is cited to the code or document that already states it and the set is
  labelled "documented thresholds", not "frozen". Shown in the README, the site and the roll-up.
- **Governance pack** (`governance/`): model inventory, findings register (every unmet threshold and every sign-off
  check not Pass), evidence ledger (every report KPI -> source file), data dictionary, provenance log, policy change
  log, correction register (the figures corrected in 1.1.0 and 1.2.1), data-quality results, pinned packages.
- **Platform config** (`config/`): pipeline config, data contract, data-quality rules.
- **`src/runtime/`**: WARP notebook runtime and temperature monitor, copied from Corporate (notebooks not edited or
  re-executed).
- **Checks:** `scripts/build_reports.py --check` in CI; `scripts/check_report_consistency.py` now also checks every
  stage KPI in every format of its pack, the same-truth hash in each format, and roll-up = stages (0 conflicts,
  0 problems); `tests/test_exec_reports.py` (21 tests; 53 in total). README gains "The 4 stages", the reporting workflow diagram
  and a live-report table for every stage and format; the site gains stage cards.

## 1.2.1 - 2026-12-29 - cross-format consistency
- `scripts/check_report_consistency.py` checks 13 KPIs across every published format (two HTML dashboards, PDF,
  PowerPoint, Excel, Word, model cards, README, website) against the notebooks' saved results; it runs in CI and in
  the tests, and writes `reports/consistency_report.md`. Current result: 0 conflicts.
- Three hand-written documents from the first notebook-01 run (Notebook 01 report and workbook, platform master
  playbook) contradicted the final results (for example precision 69.64% vs 69.51%, savings €199,450.76 vs
  €199,995.35, Tier 1 vs Tier 2). They are moved to `reports/archive/2026-09-13_first_run/` with a note and removed
  from the website.

## 1.2.0 - 2026-12-29 - hardening release
- **Model integrity:** the API checks the model file's SHA-256 fingerprint before opening it and refuses a mismatch
  (`/ready` answers 503, `ModelIntegrityFailure` alert).
- **Access control:** named, rotatable API keys per client; per-client rate limit (429 with Retry-After); security
  headers; request ids on every response and log line; JSON logs; optional OpenTelemetry tracing.
- **Supply chain:** base and observability images pinned by digest; release signature verified in the same run;
  Kubernetes bundles pinned to the image digest; Kyverno policy that admits only signed release images.
- **Deployment:** staging overlay, Deploy workflow (staging → smoke test → approved production → smoke test →
  automatic rollback; Render), readiness probe on the verified model, `scripts/smoke_test.py`.
- **Operations:** Alertmanager, three new alerts (model not loaded, integrity failure, client rate limited), unit
  tests for the alert rules, `docs/RUNBOOK.md`, monthly drift-monitor schedule (`--serve-monitoring`).
- **Testing:** k6 load test (200 requests/s, p95 < 50 ms) and OWASP ZAP attack scan in CI; 30 tests.
- **Results:** website and README add fraud cost cut (75.4% vs no model, 10.8% vs the 0.5 threshold) and customer
  friction (6.3 false alarms per 10,000 genuine transactions).

## 1.1.0 - 2026-12-29 - platform release
- **Scoring API hardened:** API key (constant-time check), exact SHAP explanations per decision, batch scoring
  (up to 1,000), input validation, Prometheus `/metrics`, model-missing degraded mode.
- **Platform layer:** full-stack `docker-compose.yml` (API, Prometheus, Grafana), Kubernetes with Kustomize (HPA 2-10,
  PodDisruptionBudget, default-deny NetworkPolicy, TLS ingress with rate limit), five Prometheus alert rules,
  an eight-panel Grafana dashboard.
- **MLOps and AI agents:** MLflow registration with a governance-driven alias, a Prefect flow over all 13
  notebooks, and an MCP server with nine read-only tools.
- **Tests on the real champion model** (training-serving consistency, SHAP additivity, threshold optimality,
  adversarial perturbation) replace the synthetic smoke tests; 21 tests.
- **CI/CD and supply chain:** lint, type-check, tests on Python 3.11/3.12, container health check, Kubernetes and
  Prometheus validation, CodeQL, pip-audit, Trivy, SBOM, dependency review, OpenSSF Scorecard, signed release image
  with SLSA provenance, grouped Dependabot.
- **Website:** live results and every report on GitHub Pages, generated from the saved results (`scripts/build_site.py`);
  zoomable architecture view.
- **Corrections:** the README now shows the notebooks' current results (precision 69.5%, recall 82.9%, savings
  €199,995.35 ≈ $231.8K, p99 latency 0.97 ms); the model screen had 5 models, not 6; local file paths removed from
  notebooks and reports.

## NB1 — Full Analysis (2026-09-13)
Real end-to-end execution against the full 284,807-row dataset: EDA, imbalance-strategy comparison, Stage A 5-model screening, Stage B 5-fold CV, temporal-split validation, cost-optimal threshold search, SHAP, financial impact. Champion: CatBoost (CV PR-AUC 0.8482, temporal PR-AUC 0.7692). Delivered as executed notebook + Word report + Excel workbook + HTML dashboard.

## NB2 — Validation, Robustness & Deployment Readiness
Two-gate structural/concentration validation, drift-monitoring baseline, adversarial robustness test (perturbation + greedy boundary-search), real model card.

## NB3 — Continuous Monitoring
Reusable `run_monitoring_check()`; appends one real timestamped entry per run to `reports/nb3_results/drift_history.jsonl` — never overwritten.

## NB4 — Serving Consistency & Latency SLA
Runs the real, unmodified `deployment/app.py` in-process via FastAPI TestClient. Real result: exact 0.0 prediction drift across 500 real rows; server-reported P50/P95/P99 latency 0.50/0.82/0.97 ms (latest run).

## NB5 — Deepened Stress Testing
3-tier named scenario ladder, vectorized 7×15 scenario grid, reverse stress test, Amount-shock re-scoring of the real trained model.

## NB6 — Model Tiering Matrix
Disclosed 0–3-per-dimension rubric across financial exposure / regulatory scrutiny / customer impact. Real composite score 5/9 → **Tier 2** (not forced to Tier 1).

## NB7 — BCBS 239 Data Governance
Rerunnable data-quality gate (6 checks, all real) + honest mapping of real project evidence against 6 BCBS 239 principle-groups (2 explicitly marked limitation-disclosed, not fabricated compliance).

## NB8 — Regulatory Applicability, Inference Logging & Human Oversight
Regulatory applicability note (BSA/SAR, Reg E, GLBA, PSD2 — informational, not legal advice); real `InferenceLogRecord` schema, 551 real generated log records (SHA-256 feature hash, never raw values); disclosed human-review uncertainty band.

## NB9 — Governance Sign-Off Dry-Run
Auto-populates the real 4-tier `governance_signoff_template.md` from NB1–NB8's on-disk artifacts. Real result: Tier 1 10/12 Pass, Tier 2 7/7 Pass, Tier 3 2/5 Pass, Tier 4 2/6 Pass. Every Approve/Reject and signature field deliberately left blank. **Bug fixed:** a hardcoded line-index in the "Audit trail exists" check grabbed the wrong field from the model card; fixed to search for the real commit-hash line.

## NB10 — Command Center Dashboard
Regenerated to cover all 11 real sections (NB1–NB9, up from NB1-only). Chart.js and 2 real PNGs embedded as base64 for fully offline rendering. **Bug fixed:** embedding the minified Chart.js as a plain Python string corrupted its backslash-heavy regex literals (`Chart is not defined` at runtime); fixed by base64-encoding at generation time.

## NB11 — Executive Rollup Reports
One run produces a PDF (11 real pages), a PPTX deck (10 slides), and an XLSX workbook (10 sheets, including a live Excel formula for savings-vs-no-model). 8 role-based SMART Go/Conditional/Hold decisions, each cited to a real field. **Bugs fixed:** an f-string with an illegal embedded backslash (extracted to a small lookup helper); a leftover placeholder string in the XLSX "Source Notebook" column.

## NB12 — Ultimate Word Report
Full Word document (python-docx): cover page, Executive Summary, 10 numbered sections, 5 real matplotlib charts (including a polar radar of NB6's rubric), sourced-constants appendix. Ran clean on first verification — no bugs found.

## NB13 — World-Class Interactive Dashboard
Extends NB10 to a dark/light-theme design with scroll-reveal animation, animated KPI counters, 2 new slicers, and 6 new real chart sections (confusion-matrix doughnut, model-tiering radar, BCBS239 polarArea, drift-history line, inference-log histogram, reverse-stress line) — 17 sections total, each with an auto-generated 2-line real-data "story". **Bug fixed:** the KPI strip was built dynamically after the page's one-time scroll-reveal observer had already run, so the 7 KPI cards would never have become visible; fixed by re-observing them after they render.

## Repository hardening
Architecture diagram, CI workflow, CONTRIBUTING/ROADMAP/CHANGELOG, and this README rewrite added to bring the repo to the same standard as the AMEX RiskIQ and Home Credit portfolio repos.
