# FraudShield operations runbook

What to do when an alert fires, how to release, deploy, roll back, rotate keys and change the model. Every command is
run from the repository root. Kubernetes namespaces: `fraud-risk` (production) and `fraud-risk-staging`.

## 1. Alerts

Prometheus evaluates `deploy/observability/alerts.yml` every 15 s; Alertmanager sends them to the on-call webhook.

| Alert | Severity | What it means | First steps |
|---|---|---|---|
| **ScoringServiceDown** | critical | Prometheus cannot reach the API for 1 minute; transactions are not scored | `kubectl -n fraud-risk get pods` · `kubectl -n fraud-risk describe pod <pod>` · `kubectl -n fraud-risk logs <pod> --previous`. If a new version is crash-looping, roll back (section 4). The card system must fall back to its rule set while the API is down. |
| **ModelNotLoaded** | critical | The API runs but has no model, so `/score` answers 503 and `/ready` takes the pod out of the Service | Search the pod log for `MODEL NOT LOADED`. A missing file means a broken image: roll back. `fingerprint mismatch` means the next row. |
| **ModelIntegrityFailure** | critical | The model file does not match its SHA-256 fingerprint | **Security incident.** Do not override. Stop the rollout (`kubectl -n fraud-risk rollout pause deployment/fraudshield-api`), roll back, keep the pod for forensics, check which image digest is running (`kubectl -n fraud-risk get pod <pod> -o jsonpath='{.status.containerStatuses[0].imageID}'`) against the signed release, and tell security. |
| **ScoringServerErrors** | critical | More than 1% of requests answer 5xx for 5 minutes | Look for `scoring failed` in the JSON logs (`kubectl logs ... \| grep '"level": "ERROR"'`). Usually a bad deployment: roll back. |
| **ScoringLatencyAboveSLO** | warning | p95 latency above 50 ms for 10 minutes | Check CPU throttling (`kubectl -n fraud-risk top pods`) and the HPA (`kubectl -n fraud-risk get hpa`). If the HPA is at 10 pods, raise `maxReplicas`. A large share of `explain: true` calls costs about 3x more CPU. |
| **FlagRateDrift** | warning | More than 1.03% of transactions flagged for 30 minutes (5x the validated 0.21%) | Do not change the threshold. Run the drift monitor (`python orchestration/pipeline_flow.py --only 03`) and read `reports/nb3_results/drift_history.jsonl`. Check with fraud operations whether there is a real attack. If the data has shifted, open a "Model risk finding" issue. |
| **UnauthorisedRequestSpike** | warning | More than one rejected request per second | Find the source at the ingress logs. A client with an expired key: give it the new key. Unknown sources: block at the ingress or firewall. |
| **ClientRateLimited** | warning | One client keeps exceeding its per-client limit | `fs_rate_limited_total{client=...}` names it. A runaway job or retry loop: contact the owner. Raise `FRAUDSHIELD_RATE_LIMIT_RPS` only for a known, planned load. |

Request ids: every response carries `X-Request-ID`, and every log line has `request_id`, so a complaint about one
decision can be traced: `kubectl -n fraud-risk logs -l app.kubernetes.io/name=fraudshield-api | grep '<id>'`.
Log lines name the caller only by `client_ref` (one-way, so nothing from the key configuration reaches the logs);
find a client's reference with
`python -c "import hashlib,sys; print('c-'+hashlib.sha256(sys.argv[1].encode()).hexdigest()[:10])" analyst-ui`.
Metrics (`fs_client_requests_total`, `fs_rate_limited_total`) use the readable client name.

**Alert destination:** put the webhook address in `deploy/observability/alertmanager/secrets/webhook-url` (Docker
Compose; the folder is git-ignored) or create the Kubernetes secret `alertmanager-webhook` with a `webhook-url` key
for your cluster's Alertmanager. The repository never contains the address.

## 2. Release

1. Merge to `main` with every check green (CI, Security).
2. GitHub → Releases → **Draft a new release** → tag `vX.Y.Z` on `main` → **Publish**.
3. The Release workflow builds the image, signs it (Sigstore cosign, keyless), verifies the signature, attaches the
   SBOM and build provenance, scans it, and publishes `fraudshield-k8s.yaml` and `fraudshield-k8s-staging.yaml`
   pinned to the image **digest**.

Verify a release by hand:
```bash
cosign verify ghcr.io/rnanda19/fraudshield-api:X.Y.Z \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-identity-regexp '^https://github.com/rnanda19/FraudShield_Enterprise_Risk_Intelligence_Platform/.github/workflows/release.yml@refs/tags/v'
```

## 3. Deploy

The Deploy workflow runs after every successful release: **staging → smoke test → production (manual approval in
the GitHub environment "production") → smoke test → automatic rollback on failure**, plus Render when configured.
Targets without secrets are skipped with a notice. One-time setup:

| Setting | Where |
|---|---|
| `KUBE_CONFIG_STAGING`, `KUBE_CONFIG_PRODUCTION` (base64 kubeconfig) | repository secrets |
| `FRAUDSHIELD_SMOKE_KEY` (an API key listed in `FRAUDSHIELD_API_KEYS` as `smoke-test:<key>`) | repository secrets |
| `RENDER_DEPLOY_HOOK_URL` | repository secret (Render → service → Settings → Deploy Hook) |
| `STAGING_URL`, `PRODUCTION_URL`, `RENDER_URL` | repository variables |
| Required reviewer on environment `production` | Settings → Environments |
| Kyverno + `deploy/k8s/policies/verify-fraudshield-image.yaml` | each cluster, once |

By hand: `kubectl apply -f fraudshield-k8s-staging.yaml` (from the release assets), then
`python scripts/smoke_test.py --url https://<staging host> --key <key>`.

## 4. Roll back

```bash
kubectl -n fraud-risk rollout undo deployment/fraudshield-api      # previous ReplicaSet
kubectl -n fraud-risk rollout status deployment/fraudshield-api
python scripts/smoke_test.py --url https://<host> --key <key>
```
To go to a specific release, apply that release's `fraudshield-k8s.yaml`. Render: Dashboard → service → Events →
**Rollback** on the previous deploy.

## 5. Rotate an API key (no downtime)

1. Add the new key next to the old one: `FRAUDSHIELD_API_KEYS="analyst-ui:OLD,analyst-ui-2027:NEW"` in the secret
   `fraudshield-api-key`, then `kubectl -n fraud-risk rollout restart deployment/fraudshield-api`.
2. Move the client to the new key; watch `fs_client_requests_total{client="analyst-ui"}` fall to zero.
3. Remove the old entry and restart again. Keys are never logged or exposed in metrics (only client names are).

## 6. Change the model or the threshold

A model change is a governed change, never a hot fix:
1. Re-run notebooks 01-09 on the real data (`python orchestration/pipeline_flow.py`); the validation gates stay as
   they are - they are never lowered to let a model pass.
2. Copy the new `champion_model.pkl` into `deployment/model/` and write its fingerprint:
   `sha256sum deployment/model/champion_model.pkl | awk '{print $1"  champion_model.pkl"}' > deployment/model/champion_model.pkl.sha256`
3. Update `MODEL_VERSION` and `DECISION_THRESHOLD` together in `deployment/Dockerfile`, `render.yaml` and the tests.
4. Rebuild the reports (`python orchestration/pipeline_flow.py --from 10`), the site (`python scripts/build_site.py`),
   register the model (`python mlops/register_model.py`), open a pull request with the "Model change" boxes ticked,
   and release.

## 7. Monthly drift monitoring

On the machine that holds `creditcard.csv` (or the production feature extract):
```bash
python orchestration/pipeline_flow.py --serve-monitoring           # stays running; notebook 03 at 07:00 on the 1st
```
Each run appends one entry to `reports/nb3_results/drift_history.jsonl`; commit it so the history builds up.
Windows alternative: Task Scheduler → Create Basic Task → Monthly → action
`python orchestration/pipeline_flow.py --only 03` with "Start in" set to the repository folder.

## 8. Contacts and ownership

| Role | Owner |
|---|---|
| Service owner, model owner | @rnanda19 (CODEOWNERS) |
| Model risk approval | named approver in the sign-off package (`reports/nb9_results/`) - left blank until a real person signs |
| Security incidents | private advisory: Security → Report a vulnerability |
