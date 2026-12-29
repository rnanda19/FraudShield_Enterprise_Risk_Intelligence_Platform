# 0001 - Set the operating threshold by minimising real costs, not at 0.5

- Status: accepted · Date: 2026-09-13

## Context
Fraud is 0.17% of transactions. At the default 0.5 a model looks precise but misses frauds that cost far more than a
false alarm. The two errors have very different, measurable costs.

## Decision
Notebook 01 searches every candidate threshold (vectorised, O(n log n)) for the lowest total of missed-fraud losses
(LexisNexis cost multiplier 4.41 × amount) plus false-alarm costs (Aite-Novarica/Statista false-decline cost 9.2% of
amount). The result, 0.0443, is the API default (`DECISION_THRESHOLD`), set in the Dockerfile, Kubernetes and Render.

## Consequences
The threshold is tied to the cost benchmarks: if they change, notebook 01 is re-run and the threshold is changed in
all three places together. A test checks the chosen threshold is the brute-force minimum.
