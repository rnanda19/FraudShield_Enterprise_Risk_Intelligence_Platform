# 0007 - Verify the model fingerprint before loading it

- Status: accepted · Date: 2026-12-29

## Context
The champion model is a Python pickle. Opening a pickle can run code, so a swapped or altered model file is a way
to take over the scoring container, and an accidental mix-up would silently change every decision.

## Decision
The model ships with `champion_model.pkl.sha256`. The API hashes the file and opens it only if the fingerprint
matches (or matches `MODEL_SHA256` when set). A mismatch is refused: `/ready` answers 503 so Kubernetes sends no
traffic, the `ModelIntegrityFailure` alert fires, and the runbook treats it as a security incident. Loading
without a fingerprint needs an explicit development override.

## Consequences
Every model change must update the fingerprint file in the same pull request (a test checks it). Together with
the signed, digest-pinned image, this links each decision to an exact, verified model.
