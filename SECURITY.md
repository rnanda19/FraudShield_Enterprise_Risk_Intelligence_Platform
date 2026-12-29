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
| Repository | Trivy scan for vulnerabilities, secrets and misconfiguration; OpenSSF Scorecard; third-party actions pinned by commit |
| Container | non-root user 10001, read-only root filesystem, all Linux capabilities dropped, seccomp RuntimeDefault, one process per container |
| Supply chain | release image signed keylessly with Sigstore cosign, SLSA build provenance attested, SBOM (software bill of materials) attached |
| Runtime | `X-API-Key` on every scoring endpoint (constant-time comparison); TLS at the Kubernetes ingress; default-deny NetworkPolicy; rate limit 100 requests/s; batch limit 1,000 |
| Data | raw data never committed; inference logs keep a SHA-256 hash of the features, never the raw values |

## Accepted advisories
Advisories with **no fixed release** that were assessed and accepted. Each is ignored by name only (`.trivyignore`,
`pip-audit --ignore-vuln`) and re-checked whenever Dependabot proposes an upgrade.

| Advisory | Package | Why it does not apply here | Reviewed |
|---|---|---|---|
| CVE-2026-92786 | lightgbm 4.7.0 | Needs a crafted model file. LightGBM is only a screened challenger in notebook 01 and is not in the API image; it never loads an outside model file. | 2026-12-29 |
| CVE-2026-137940 | pillow 13.0.0 (indirect) | Needs `ImageMath` on a crafted image. The API never reads images; the report notebooks only write charts they drew themselves. | 2026-12-29 |
