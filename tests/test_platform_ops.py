"""Operations layer: pipeline order (Prefect flow), registry summary (MLflow) and the AI-agent tool server (MCP).
None of these tests needs the raw dataset, a running service, MLflow or Prefect installed."""

from __future__ import annotations

import pytest

from conftest import ROOT, load_module

flow = load_module("fs_pipeline_flow", "orchestration/pipeline_flow.py")
reg = load_module("fs_register_model", "mlops/register_model.py")


def test_pipeline_runs_all_13_notebooks_in_order():
    steps = flow.plan()
    assert [s[0] for s in steps] == [f"{i:02d}" for i in range(1, 14)]
    assert all(p.exists() for _, p, _ in steps)
    assert steps[0][2] == "build" and {s[2] for s in steps[1:9]} == {"validate"}
    assert [s[0] for s in flow.select(steps, "10", None)] == ["10", "11", "12", "13"]
    assert [s[0] for s in flow.select(steps, None, "report")] == ["10", "11", "12", "13"]
    with pytest.raises(SystemExit):
        flow.select(steps, "99", None)


def test_registry_summary_follows_governance():
    s = reg.summarise()
    m = s["metrics"]
    assert s["params"]["champion"] == "CatBoost"
    assert m["signoff_checks_passed"] == 21 and m["signoff_checks_total"] == 30
    assert s["validated"] is False  # sign-off incomplete -> registered as "conditional", never "champion"
    assert 0.0443 < m["threshold"] < 0.0444 and m["serving_max_abs_diff"] == 0.0
    assert len(s["params"]["model_sha256"]) == 64


mcp_mod = pytest.importorskip("mcp")


@pytest.fixture()
def agent(monkeypatch):
    monkeypatch.setenv("FRAUDSHIELD_URL", "http://127.0.0.1:9")  # nothing listens on the discard port
    monkeypatch.setenv("FRAUDSHIELD_ROOT", str(ROOT))
    return load_module("fs_mcp_server", "agents/mcp_server.py")


def test_agent_tools_are_read_only(agent):
    tools = agent.mcp._tool_manager.list_tools()
    names = {t.name for t in tools}
    assert {"score_transaction", "headline_results", "governance_signoff", "drift_status"} <= names
    assert all(t.annotations and t.annotations.read_only_hint for t in tools)
    assert not any(w in n for n in names for w in ("approve", "write", "update", "delete", "set_"))


def test_agent_serves_saved_results(agent):
    h = agent.headline_results()
    assert h["champion"] == "CatBoost" and h["confusion_matrix"] == [[284136, 179], [84, 408]]
    g = agent.governance_signoff()
    assert (g["checks_passed"], g["checks_total"]) == (21, 30)
    assert agent.drift_status()["runs_recorded"] >= 1
    assert agent.model_tier()["model_tier"] == 2


def test_agent_reports_unreachable_service(agent):
    out = agent.score_transaction({"V1": 0.0})
    assert "unreachable" in out["error"]


def test_readme_and_site_match_saved_results():
    """The README results block and the website are generated from the notebooks' JSON: they must be current."""
    import subprocess
    import sys

    out = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "build_site.py"), "--check"], capture_output=True, text=True
    )
    assert out.returncode == 0, out.stdout + out.stderr
