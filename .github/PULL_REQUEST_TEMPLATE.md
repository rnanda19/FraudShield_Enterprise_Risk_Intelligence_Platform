## What and why
<!-- One paragraph: the change and the business reason. Link the issue: Closes #123 -->

## Type
- [ ] Feature  - [ ] Fix  - [ ] Model change (champion, threshold, features)  - [ ] Infrastructure  - [ ] Docs

## Checks
- [ ] `make check` passes locally (lint, tests, notebook syntax, site and README current)
- [ ] Tests added or updated
- [ ] No data files or secrets added
- [ ] Reports and the site re-generated if any reported number changed (`python scripts/build_site.py`)

## Model changes only
- [ ] Notebooks 01-09 re-run on the real data; validation gates unchanged (never lowered)
- [ ] Model card, sign-off package and `DECISION_THRESHOLD` (Dockerfile, Kubernetes, Render) updated together
