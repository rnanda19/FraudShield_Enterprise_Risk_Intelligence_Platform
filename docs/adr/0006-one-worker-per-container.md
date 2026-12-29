# 0006 - One Uvicorn worker per container

- Status: accepted · Date: 2026-12-29

## Context
Several workers in one container each keep their own Prometheus counters, so the scraped numbers would be partial,
and CatBoost already uses threads inside a request.

## Decision
Each container runs one worker (`--workers 1`, `OMP_NUM_THREADS=1`). Throughput comes from replicas: the
Kubernetes HPA scales from 2 to 10 pods at 65% CPU, with a PodDisruptionBudget keeping at least one pod up.

## Consequences
Metrics are exact per pod and Prometheus adds them up. Capacity planning is in pods, not workers.
