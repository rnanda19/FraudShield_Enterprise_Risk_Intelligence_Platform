"""Every published report states the same headline numbers as the notebooks' saved results."""

from __future__ import annotations

import importlib.util
import sys

from conftest import ROOT


def _mod():
    spec = importlib.util.spec_from_file_location(
        "consistency", ROOT / "scripts" / "check_report_consistency.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["consistency"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_all_reports_agree_with_saved_results():
    assert _mod().run(quiet=True) == 0, (ROOT / "reports" / "consistency_report.md").read_text(
        encoding="utf-8"
    )


def test_checker_detects_a_contradicting_value():
    m = _mod()
    k = {x.name: x for x in m.kpis()}
    assert m.check(k["Precision"], "Real precision (OOF) 69.51% on all rows").status == "MATCH"
    assert m.check(k["Precision"], "Real precision (OOF) 69.64% on all rows").status == "CONFLICT"
    assert m.check(k["Recall"], "precision / recall 69.51% / 82.52%").status == "CONFLICT"
    assert m.check(k["Savings vs no model (EUR)"], "savings vs no model: €200.0K").status == "MATCH"
    assert m.check(k["Savings vs no model (EUR)"], "savings vs no model: €199,450.76").status == "CONFLICT"
    assert m.check(k["Models screened"], "the 6-model screen").status == "CONFLICT"
    assert m.check(k["Materiality tier"], "Model tier: Tier 1").status == "CONFLICT"
    assert m.check(k["p99 latency (ms)"], "p99 0.97 ms in-process").status == "MATCH"
