# 0004 - The MLflow alias follows the sign-off verdict

- Status: accepted · Date: 2026-12-29

## Context
A registry that promotes the best metric would mark a model "champion" before model risk has signed it off.

## Decision
`mlops/register_model.py` reads the sign-off package from notebook 09. The alias is `champion` only when every check
passes; otherwise `conditional` (currently 21 of 30 checks pass). Human approval fields stay blank - code never
fills them.

## Consequences
Deployments that resolve the alias get an explicit governance status. Moving to `champion` requires real approvals.
