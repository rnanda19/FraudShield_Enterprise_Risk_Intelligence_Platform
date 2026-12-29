# Security policy

## Supported versions
| Version | Supported |
|---|---|
| 1.x (main) | ✅ security fixes |

## Reporting a vulnerability
Please **do not open a public issue**. Use GitHub's private reporting: **Security → Report a vulnerability** on this
repository. You will get an acknowledgement within 5 working days and a fix or a documented decision within 30 days.

## What protects this platform
| Layer | Control |
|---|---|
| Code | CodeQL code scanning (GitHub default setup, Python and Actions) on every push and pull request; flake8/mypy; pre-commit with gitleaks secret scanning |
| Dependencies | pip-audit on every requirements file, weekly; grouped Dependabot for pip, GitHub Actions and the base image; dependency review on pull requests |
| Attack testing | OWASP ZAP active scan of the running API on every pull request; High findings fail the build |
| Repository | Trivy scan for vulnerabilities, secrets and misconfiguration; OpenSSF Scorecard; third-party actions pinned by commit |
| Model | SHA-256 fingerprint verified before the model file is opened; a mismatch is refused and raises the ModelIntegrityFailure alert |
| Container | base image pinned by digest; non-root user/group 10001, read-only root filesystem, all Linux capabilities dropped, seccomp RuntimeDefault, one process per container |
| Supply chain | release image signed keylessly with Sigstore cosign and the signature verified in the same run; SLSA build provenance attested; SBOM (software bill of materials) attached; Kubernetes bundles pinned to the digest; Kyverno admission policy admits only images signed by the release workflow |
| Runtime | named `X-API-Key` keys per client (constant-time comparison, rotation without downtime); per-client rate limit in the API (429 with Retry-After) plus 100 requests/s at the ingress; batch limit 1,000; security headers; TLS at the Kubernetes ingress; default-deny NetworkPolicy |
| Data | raw data never committed; JSON logs carry request ids and decisions, never feature values; inference logs keep a SHA-256 hash of the features |

Incident handling for each alert, key rotation and rollback: [docs/RUNBOOK.md](docs/RUNBOOK.md).

## Accepted advisories
Advisories with **no fixed release** that were assessed and accepted. Each is ignored by name only (`.trivyignore`,
`pip-audit --ignore-vuln`) and re-checked whenever Dependabot proposes an upgrade.

| Advisory | Package | Why it does not apply here | Reviewed |
|---|---|---|---|
| CVE-2026-92786 | lightgbm 4.7.0 | Needs a crafted model file. LightGBM is only a screened challenger in notebook 01 and is not in the API image; it never loads an outside model file. | 2026-12-29 |
| CVE-2026-137940 | pillow 13.0.0 (indirect) | Needs `ImageMath` on a crafted image. The API never reads images; the report notebooks only write charts they drew themselves. | 2026-12-29 |
