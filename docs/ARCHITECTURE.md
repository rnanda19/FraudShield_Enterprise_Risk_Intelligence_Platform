# System Architecture - FraudShield

![System architecture](architecture/system_architecture.svg)

FraudShield follows the layered pattern bank fraud teams use for card-transaction scoring: a **model factory** that
screens, cross-validates and cost-optimises a champion; a **governance layer** under model-risk management (two-gate
validation, drift monitoring, stress tests, materiality tiering, BCBS 239 data governance, a four-tier sign-off); a
**secured scoring API** in a container on Kubernetes; an **MLOps layer** (MLflow model registry, Prefect
orchestration); an **AI-agent layer** (Model Context Protocol, MCP); and an **executive reporting layer**, with CI/CD
(continuous integration / continuous delivery), observability and security across every layer. Views follow the C4
approach (Context → Containers → Deployment).

**Built** = implemented and tested in this repository. **Target state** = what an institution adds in production;
listed in [Built vs target state](#8-built-vs-target-state).

---

## 1. Context (C4 level 1)

```mermaid
flowchart LR
    classDef ext fill:#1e3a5f,stroke:#38bdf8,color:#e0f2fe
    classDef core fill:#2e1065,stroke:#a78bfa,color:#ede9fe
    classDef user fill:#422006,stroke:#facc15,color:#fef9c3
    DATA[("Card transactions<br/>Kaggle mlg-ulb/creditcardfraud<br/>284,807 rows · PCA-anonymised")]:::ext
    PLAT["FraudShield<br/>CatBoost champion · cost-optimal threshold ·<br/>governance · scoring API · reports"]:::core
    OPS(["Fraud operations<br/>analysts"]):::user
    EXE(["Executives and<br/>risk committees"]):::user
    MRM(["Model risk management<br/>validators · auditors"]):::user
    AGT(["AI assistants<br/>Claude · Copilot · in-house LLMs"]):::user
    AUTH(["Card authorisation<br/>system (target)"]):::user
    DATA --> PLAT
    PLAT -->|FLAG / PASS + SHAP reasons| OPS
    PLAT -->|dashboards · PDF · PPTX · XLSX · DOCX| EXE
    PLAT -->|model card · tier · sign-off package| MRM
    PLAT -->|MCP tools, read-only| AGT
    AUTH -.->|real-time scoring call| PLAT
```

## 2. Containers (C4 level 2)

```mermaid
flowchart TB
    classDef nb fill:#0f2a44,stroke:#38bdf8,color:#e0f2fe
    classDef svc fill:#2e1065,stroke:#a78bfa,color:#ede9fe
    classDef ops fill:#052e16,stroke:#4ade80,color:#dcfce7
    subgraph Build["Notebooks 01-13 (reports/nbN_results/)"]
        N1["01 Model build<br/>5-model screen · 5-fold CV · threshold · SHAP"]:::nb
        N2["02-05 Validation<br/>two-gate · drift · serving consistency · stress"]:::nb
        N3["06-09 Governance<br/>tier · BCBS 239 · inference log · sign-off"]:::nb
        N4["10-13 Reporting<br/>2 dashboards · PDF · PPTX · XLSX · DOCX"]:::nb
        N1 --> N2 --> N3 --> N4
    end
    API["Scoring API (FastAPI)<br/>/score · /score/batch · /model_info<br/>/health · /metrics"]:::svc
    MCP["MCP server<br/>9 read-only tools"]:::svc
    PROM["Prometheus<br/>8 alert rules → Alertmanager"]:::ops
    GRAF["Grafana<br/>8-panel dashboard"]:::ops
    MLF["MLflow registry<br/>alias from sign-off"]:::ops
    PRE["Prefect flow<br/>13 notebooks in order"]:::ops
    SITE["GitHub Pages site<br/>scripts/build_site.py"]:::ops
    N1 -->|champion_model.pkl| API
    N3 -->|sign-off 21/30| MLF
    N4 --> SITE
    PRE -.runs.-> Build
    MCP -->|X-API-Key| API
    MCP -->|saved results| N3
    PROM -->|scrape /metrics| API
    GRAF --> PROM
```

## 3. Layers and where they live

| Layer | What it does | Code |
|---|---|---|
| Model build | imbalance strategies, 5-model screen, 5-fold CV with bootstrap interval, temporal split, cost-optimal threshold, SHAP | `notebooks/01_*`, `src/model_benchmark.py`, `src/class_imbalance_utils.py` |
| Validation | two-gate structural/concentration checks, adversarial robustness, drift baseline and append-only history, training-serving consistency and latency, stress ladder | `notebooks/02-05`, `src/two_gate_validation.py`, `src/drift_monitoring.py`, `src/adversarial_robustness.py` |
| Governance | materiality tier, BCBS 239 data-quality gate, regulatory note, inference-log schema, four-tier sign-off with human fields blank | `notebooks/06-09`, `docs/governance_signoff_template.md` |
| Serving | API key, validation, exact SHAP per decision, batch scoring, Prometheus metrics | `deployment/` |
| Platform | Docker Compose, Kubernetes (Kustomize base + production), Render blueprint | `docker-compose.yml`, `deploy/k8s/`, `render.yaml` |
| Observability | Prometheus scrape and alerts, Grafana dashboard | `deploy/observability/` |
| MLOps | MLflow registration, Prefect orchestration | `mlops/`, `orchestration/` |
| AI agents | MCP server over the API and the saved results | `agents/` |
| Reporting | dashboards, executive reports, website and README results | `notebooks/10-13`, `scripts/build_site.py` |

## 4. Scoring request

```mermaid
sequenceDiagram
    participant C as Client (authorisation system, analyst tool or MCP agent)
    participant A as Scoring API
    participant M as CatBoost champion
    participant P as Prometheus
    C->>A: POST /score {features, explain}
    A->>A: request id · named X-API-Key (constant time) · per-client rate limit
    A->>A: validate 30 features, finite values, Amount ≥ 0
    A->>M: predict_proba
    M-->>A: fraud probability
    A->>A: FLAG if probability ≥ 0.0443 (cost-optimal)
    opt explain = true
        A->>M: exact SHAP values (log-odds)
        M-->>A: top 5 contributions
    end
    A-->>C: probability, decision, model version, reasons
    P->>A: GET /metrics (requests, latency, decisions)
```

Measured in CI-style tests (300 requests, one client): p95 2.7 ms per transaction, 9.1 ms with SHAP, 117 ms for a
batch of 1,000. Notebook 04 measured p99 0.97 ms in-process and exactly 0.0 difference between API and direct scoring
on 500 rows.

## 5. Deployment view

```mermaid
flowchart LR
    classDef k fill:#0f2a44,stroke:#38bdf8,color:#e0f2fe
    classDef s fill:#422006,stroke:#facc15,color:#fef9c3
    U(["Clients"]) -->|HTTPS| ING["Ingress<br/>TLS · 100 req/s limit"]:::k
    subgraph NS["Namespace fraud-risk (restricted Pod Security)"]
        ING --> SVC["Service fraudshield-api"]:::k
        SVC --> P1["Pod"]:::k
        SVC --> P2["Pod"]:::k
        SVC --> P3["Pod"]:::k
        HPA["HPA 2-10 pods at 65% CPU<br/>PDB minAvailable 1"]:::k -.-> P1
        NP["NetworkPolicy<br/>default deny"]:::k
        SEC[("Secret<br/>fraudshield-api-key")]:::s -.-> P1
    end
    REG[("ghcr.io/rnanda19/fraudshield-api<br/>signed · SBOM · provenance")]:::s -.image.-> P1
```

A pod receives traffic only after `/ready` confirms the fingerprint-verified model is loaded. With Kyverno
installed, a pod starts only from an image signed by this repository's release workflow
(`deploy/k8s/policies/`). The staging overlay (`fraud-risk-staging`) mirrors production with one replica; the Deploy
workflow promotes a release from staging to production and rolls back if the production smoke test fails
([RUNBOOK](RUNBOOK.md)).

Each pod runs one Uvicorn worker as user 10001 with a read-only root filesystem, all capabilities dropped and
seccomp RuntimeDefault. The production overlay sets three replicas.

## 6. MLOps and AI-agent flows

- **Registry:** `mlops/register_model.py` logs the champion with the headline metrics from notebooks 01 and 04 and
  the sign-off counts from notebook 09. The alias is `conditional` unless every sign-off check passes - the metrics
  alone never promote a model ([ADR 0004](adr/0004-registry-alias-follows-governance.md)).
- **Orchestration:** `orchestration/pipeline_flow.py` runs the 13 notebooks as Prefect tasks in dependency order
  (build → validate → report), one at a time so each stays inside its own WARP CPU cap. Executed copies go to
  `orchestration/runs/`; the notebooks write their results to `reports/` as usual.
- **Agents:** `agents/mcp_server.py` exposes nine read-only tools. Scoring tools call the secured API; result tools
  read saved outputs. No tool can change the model, the threshold or a sign-off field
  ([ADR 0005](adr/0005-ai-agents-through-the-governed-api.md)).

## 7. CI/CD and supply chain

```mermaid
flowchart LR
    PR["Push / pull request"] --> CI["CI<br/>lint · mypy · tests 3.11/3.12 · notebook syntax ·<br/>site current · k8s + Prometheus validation · container health"]
    PR --> SEC["Security<br/>CodeQL · pip-audit · Trivy · SBOM · dependency review"]
    MAIN["main"] --> SC["OpenSSF Scorecard"]
    PR --> PERF["Container<br/>smoke test · k6 load test (p95 < 50 ms) · ZAP attack scan"]
    TAG["Tag v*.*.*"] --> REL["Release<br/>image → ghcr.io · cosign sign + verify ·<br/>SLSA provenance · Trivy · digest-pinned bundles"]
    REL --> DEP["Deploy<br/>staging · smoke · approved production · rollback"]
```

## 8. Built vs target state

| Capability | Built here | Target state in a bank |
|---|---|---|
| Data | public anonymised dataset, schema and row checks | real-time feature store fed by the card-authorisation stream |
| Scoring | container with exact SHAP, autoscaling on Kubernetes | wired into the authorisation path with a fallback rule set and a latency budget |
| Monitoring | drift history, flag-rate drift alert, latency and error alerts | label feedback from chargebacks, champion-challenger, scheduled re-validation |
| Governance | sign-off package with every human field blank | named approvers, model inventory, independent validation |
| Identity | named, rotatable API keys per client | OAuth 2.0 / mTLS through the bank's gateway |
| Deployment | staging → approved production with automatic rollback, signed digest-pinned images, Kyverno admission | the bank's change-management approval in front of the production environment |
| Secrets | Kubernetes Secret | external secrets manager (Vault, cloud KMS) |
