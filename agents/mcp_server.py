"""Model Context Protocol (MCP) server: lets AI agents (Claude, Copilot agents, internal LLM assistants) use
FraudShield through governed, read-only tools.

The agent never touches the model file: scoring tools call the deployed, authenticated FastAPI service (API key,
input validation, Prometheus metrics), so every agent request is metered and logged like any other client.
Result tools serve the notebooks' saved, validated outputs. No tool can change the model, the threshold or a
governance decision, and no tool fills in a human sign-off.

    pip install "mcp>=2.4,<3" httpx
    python agents/mcp_server.py                       # stdio transport (Claude Desktop, Claude Code, IDE agents)
    python agents/mcp_server.py --http --port 8010    # streamable HTTP transport at http://127.0.0.1:8010/mcp

Environment: FRAUDSHIELD_API_KEY (sent as X-API-Key), FRAUDSHIELD_URL (default http://127.0.0.1:8000).
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

ROOT = Path(os.environ.get("FRAUDSHIELD_ROOT", Path(__file__).resolve().parents[1]))
REPORTS = ROOT / "reports"
URL = os.environ.get("FRAUDSHIELD_URL", "http://127.0.0.1:8000")
TIMEOUT = float(os.environ.get("FRAUDSHIELD_MCP_TIMEOUT", "10"))
READ_ONLY = ToolAnnotations(
    read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False
)

mcp = MCPServer(
    "fraudshield",
    title="FraudShield",
    version="1.0.0",
    instructions=(
        "Card-fraud tools for fraud operations, risk and model-validation teams. Scores come from a CatBoost "
        "champion at a cost-optimal threshold; quote the model version and threshold with every result. The "
        "model is trained on a public, anonymised research dataset, not a bank's live data: present a score as "
        "decision support for a human analyst, never as a final decision, and never fill in a sign-off."
    ),
)


def _call(method: str, path: str, body: dict | None = None) -> Any:
    headers = {"X-API-Key": os.environ.get("FRAUDSHIELD_API_KEY", "")}
    try:
        r = httpx.request(method, URL + path, json=body, headers=headers, timeout=TIMEOUT)
    except httpx.HTTPError as e:
        why = type(e).__name__
        return {"error": f"scoring service unreachable at {URL} ({why}) - start it with docker compose up"}
    if r.status_code != 200:
        return {"error": f"scoring service returned HTTP {r.status_code}", "detail": r.text[:500]}
    return r.json()


def _report(rel: str) -> dict:
    p = REPORTS / rel
    if not p.exists():
        raise FileNotFoundError(f"{rel} not found - run the notebook that writes it first")
    return json.loads(p.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- scoring (through the governed API)


@mcp.tool(annotations=READ_ONLY)
def score_transaction(features: dict[str, float], explain: bool = True) -> dict:
    """Fraud probability and FLAG/PASS decision for one card transaction. features: V1..V28 (anonymised
    components) and Amount. With explain=true the five strongest SHAP contributions (log-odds) are returned.
    """
    return _call("POST", "/score", {"features": features, "explain": explain})


@mcp.tool(annotations=READ_ONLY)
def score_transactions(transactions: list[dict[str, float]]) -> Any:
    """Score up to 1,000 transactions in one call (each a dict of V1..V28 and Amount)."""
    return _call("POST", "/score/batch", {"transactions": [{"features": t} for t in transactions]})


@mcp.tool(annotations=READ_ONLY)
def model_info() -> dict:
    """Model version, operating threshold (and why it was chosen) and the required input features."""
    return _call("GET", "/model_info")


@mcp.tool(annotations=READ_ONLY)
def service_health() -> dict:
    """Health of the scoring service (model loaded, version, whether an API key is required)."""
    return _call("GET", "/health")


# ---------------------------------------------------------------- validated results (read-only)


@mcp.tool(annotations=READ_ONLY)
def headline_results() -> dict:
    """Champion model, cross-validated and out-of-time precision-recall AUC, precision, recall, threshold and
    savings, exactly as notebook 01 measured them."""
    nb1 = _report("nb1_results/nb1_final_results.json")
    champ = nb1["champion_name"]
    cv = nb1["stage_b"][champ]
    return {
        "champion": champ,
        "cv_pr_auc": cv["mean_pr_auc"],
        "cv_pr_auc_95ci": cv["bootstrap_ci"],
        "temporal_pr_auc": nb1["temporal_pr_auc"],
        "precision": nb1["real_precision"],
        "recall": nb1["real_recall"],
        "threshold": nb1["threshold_result"]["threshold"],
        "confusion_matrix": nb1["confusion_matrix"],
        "savings_vs_no_model_eur": nb1["savings_vs_no_model"],
        "savings_vs_no_model_usd": nb1["savings_vs_no_model_usd"],
        "dataset_rows": nb1["dataset"]["rows"],
        "fraud_rate": nb1["dataset"]["fraud_rate"],
    }


@mcp.tool(annotations=READ_ONLY)
def governance_signoff() -> dict:
    """The four-tier governance sign-off package from notebook 09: every check with its evidence and status.
    Human decision fields are blank by design - report them as awaiting a named approver."""
    nb9 = _report("nb9_results/nb9_report.json")
    tiers = {
        k: [{"check": r[0], "evidence": r[1], "status": r[-1]} for r in v]
        for k, v in nb9.items()
        if k.endswith("_rows")
    }
    passed = sum(1 for v in tiers.values() for r in v if str(r["status"]).lower() == "pass")
    total = sum(len(v) for v in tiers.values())
    return {"checks_passed": passed, "checks_total": total, "tiers": tiers}


@mcp.tool(annotations=READ_ONLY)
def model_tier() -> dict:
    """Materiality tier (notebook 06) with the scores for financial exposure, regulatory scrutiny and customer
    impact."""
    return _report("nb6_results/nb6_model_tiering_matrix.json")


@mcp.tool(annotations=READ_ONLY)
def stress_scenarios() -> dict:
    """Stress-test ladder and reverse stress test from notebook 05 (projected fraud losses under shocks)."""
    return _report("nb5_results/nb5_stress_test_report.json")


@mcp.tool(annotations=READ_ONLY)
def drift_status() -> dict:
    """Latest drift-monitor run (notebook 03): feature and score drift and whether any alert fired."""
    lines = [
        ln
        for ln in (REPORTS / "nb3_results" / "drift_history.jsonl").read_text("utf-8").splitlines()
        if ln.strip()
    ]
    if not lines:
        return {"error": "no drift-monitor runs recorded yet"}
    return {"runs_recorded": len(lines), "latest": json.loads(lines[-1])}


@mcp.resource("fraudshield://model-card")
def model_card() -> str:
    """The champion's model card (notebook 02) as Markdown."""
    return (REPORTS / "nb2_results" / "model_card.md").read_text(encoding="utf-8")


@mcp.prompt()
def fraud_case_review(case_id: str) -> str:
    """Prompt template: review one flagged transaction for a fraud analyst."""
    return (
        f"Review flagged transaction {case_id}. Use score_transaction with explain=true, then model_info and "
        "drift_status. Explain the decision in plain language from the SHAP contributions, state the model version "
        "and threshold, note any active drift alert, and recommend what the analyst should check next - the "
        "analyst makes the decision, not you."
    )


def main() -> None:
    ap = argparse.ArgumentParser(description="FraudShield MCP server")
    ap.add_argument("--http", action="store_true", help="serve streamable HTTP instead of stdio")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8010)
    a = ap.parse_args()
    if a.http:
        mcp.run(transport="streamable-http", host=a.host, port=a.port)
    else:
        mcp.run()


if __name__ == "__main__":
    main()
