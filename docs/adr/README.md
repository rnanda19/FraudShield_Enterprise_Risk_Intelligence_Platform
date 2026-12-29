# Architecture decision records

Short records of the decisions that shape the platform ([MADR](https://adr.github.io/madr/) format). A decision is
never edited after it is accepted; a new record supersedes it.

| ADR | Decision | Status |
|---|---|---|
| [0001](0001-cost-optimal-threshold.md) | Set the operating threshold by minimising real fraud and false-alarm costs, not at 0.5 | Accepted |
| [0002](0002-champion-by-cross-validation-with-out-of-time-disclosure.md) | Choose the champion by cross-validation and always disclose the out-of-time result beside it | Accepted |
| [0003](0003-downstream-reads-saved-results.md) | Reports, the website and the README read saved results; nothing downstream recomputes | Accepted |
| [0004](0004-registry-alias-follows-governance.md) | The MLflow alias follows the sign-off verdict, never the metrics alone | Accepted |
| [0005](0005-ai-agents-through-the-governed-api.md) | AI agents score only through the secured API, with read-only tools | Accepted |
| [0006](0006-one-worker-per-container.md) | One Uvicorn worker per container; scale with Kubernetes replicas | Accepted |
| [0007](0007-verify-model-fingerprint-before-loading.md) | Verify the model fingerprint before loading it | Accepted |
| [0008](0008-one-feed-every-format-per-stage.md) | One report feed per stage drives Word, Excel, PowerPoint, PDF, HTML and Power BI | Accepted |
