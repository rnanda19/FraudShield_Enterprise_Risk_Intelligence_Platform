# 0005 - AI agents score only through the secured API, read-only

- Status: accepted · Date: 2026-12-29

## Context
Analysts want an assistant that can score a transaction and explain it, without an ungoverned path to the model.

## Decision
An MCP (Model Context Protocol) server exposes nine tools. Scoring tools call the deployed API with the API key, so
agent traffic is authenticated, validated and counted in Prometheus like any client. Result tools read the saved
outputs. Every tool is annotated read-only; none can change the model, the threshold or a sign-off field.

## Consequences
Agents see only what the API and the saved results already publish. A new capability means a new reviewed tool.
