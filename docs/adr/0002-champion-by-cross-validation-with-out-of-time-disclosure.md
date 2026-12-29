# 0002 - Champion by cross-validation, out-of-time result always disclosed

- Status: accepted · Date: 2026-09-13

## Context
A single validation split can pick a lucky model. Card fraud also shifts over time, so a random split overstates
performance on future transactions.

## Decision
Five models are screened on a validation split; the leaders go through 5-fold stratified cross-validation with a
bootstrap 95% interval, and the best mean precision-recall AUC wins (CatBoost, 0.848). The model is also trained on
earlier and tested on later transactions (0.769). Both numbers are shown together in every report and on the website.

## Consequences
The headline is honest rather than flattering. The gap between 0.848 and 0.769 is a disclosed limitation that the
monitoring notebooks track.
