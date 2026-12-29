"""Per-stage report packs: one feed -> Word, Excel, PowerPoint, PDF, HTML and Power BI, all with the same truth."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from reporting import exec_report as XR  # noqa: E402
from reporting import feeds as FD  # noqa: E402

UNITS = [(c, v[0]) for c, v in FD.UNITS.items()] + [("ROLLUP", FD.ROLLUP_DIR)]


def _summary(code: str, folder: str) -> dict:
    name = "99_Executive_Rollup_summary.json" if code == "ROLLUP" else f"{code}_summary.json"
    return json.loads((ROOT / folder / "artifacts" / name).read_text(encoding="utf-8"))


def _text(path: Path) -> str:
    import check_report_consistency as C

    return C.norm(C.text_of(path))


def test_feeds_read_only_saved_results_and_cite_sources():
    for code, fn in FD.STAGE_FEEDS.items():
        f = fn()
        assert f["kpis"] and f["criteria"], code
        for k in f["kpis"]:
            assert (ROOT / k["source"]).exists(), (code, k)
        for c in f["criteria"]:
            assert c["status"] in ("Pass", "Fail") and c["documented_in"], (code, c)
            assert (ROOT / c["source"]).exists(), (code, c)


def test_committed_feeds_match_the_saved_results():
    """build_reports --check: every summary, roll-up feed, model card, README and governance file is current."""
    r = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "build_reports.py"), "--check"],
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.parametrize("code,folder", UNITS)
def test_every_format_written(code, folder):
    rep = ROOT / folder / "reports"
    stem = f"{code}_Executive_Report"
    for sub, ext in (
        ("word", "docx"),
        ("excel", "xlsx"),
        ("powerpoint", "pptx"),
        ("pdf", "pdf"),
        ("html", "html"),
    ):
        p = rep / sub / f"{stem}.{ext}"
        assert p.exists() and p.stat().st_size > 5000, p
    pbi = rep / "powerbi"
    assert (pbi / f"{code}_Power_BI_Dashboard.pbix").exists()  # placeholder, opened in Power BI Desktop
    assert (pbi / f"{code}_PowerBI_build_guide.md").exists()
    assert (pbi / "data" / f"{code}_kpis.csv").exists()
    assert (rep / "README.md").exists() and (ROOT / folder / "README.md").exists()


@pytest.mark.parametrize("code,folder", UNITS)
def test_same_truth_hash_identical_across_formats(code, folder):
    s = _summary(code, folder)
    h = s["same_truth_sha256"]
    rep = ROOT / folder / "reports"
    stem = f"{code}_Executive_Report"
    for sub, ext in (
        ("word", "docx"),
        ("excel", "xlsx"),
        ("powerpoint", "pptx"),
        ("pdf", "pdf"),
        ("html", "html"),
    ):
        assert h in _text(rep / sub / f"{stem}.{ext}"), (code, ext)
    assert h in (rep / "powerbi" / "data" / f"{code}_same_truth.csv").read_text(encoding="utf-8")
    assert h in (rep / "README.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("code,folder", UNITS)
def test_every_kpi_in_every_format(code, folder):
    s = _summary(code, folder)
    rep = ROOT / folder / "reports"
    stem = f"{code}_Executive_Report"
    for sub, ext in (("word", "docx"), ("excel", "xlsx"), ("powerpoint", "pptx"), ("html", "html")):
        t = _text(rep / sub / f"{stem}.{ext}")
        for k in s["kpis"]:
            assert str(k["value"]) in t, (code, ext, k["label"])


def test_rollup_equals_units():
    r = _summary("ROLLUP", FD.ROLLUP_DIR)
    units = {c: _summary(c, f) for c, f in UNITS if c != "ROLLUP"}
    assert r["criteria_met"] == sum(u["criteria_met"] for u in units.values())
    assert r["criteria_total"] == sum(u["criteria_total"] for u in units.values())
    for c, u in units.items():
        rec = json.loads(
            (ROOT / FD.ROLLUP_DIR / "artifacts" / f"{c}_rollup.json").read_text(encoding="utf-8")
        )
        assert rec["same_truth_sha256"] == u["same_truth_sha256"] == r["per_unit"][c]["sha256"]
        assert rec["kpis"] == u["kpis"] and rec["criteria"] == u["criteria"]
    unit_values = {(k["label"], k["value"]) for u in units.values() for k in u["kpis"]}
    for k in r["kpis"][1:]:
        assert (k["label"], k["value"]) in unit_values, k


def test_generator_writes_every_format_with_the_hash(tmp_path):
    import build_reports as B

    feed = B.prepare(FD.feed_s4())
    h = feed["same_truth_sha256"]
    assert h == FD.feed_hash(feed)
    out = {
        "word": XR.write_word(feed, tmp_path / "r.docx"),
        "excel": XR.write_excel(feed, tmp_path / "r.xlsx", None, feed.get("excel_charts")),
        "pptx": XR.write_pptx(feed, tmp_path / "r.pptx"),
        "pdf": XR.write_pdf(feed, tmp_path / "r.pdf"),
        "html": XR.write_html(feed, tmp_path / "r.html", template="fraudshield_report.html"),
    }
    XR.write_powerbi(feed, tmp_path / "pbi", None, "X.pbix")
    for k, p in out.items():
        assert p.stat().st_size > 5000 and h in _text(p), k
    assert (tmp_path / "pbi" / "X.pbix").stat().st_size == 0


def test_documented_thresholds_total_in_readme_and_site():
    r = _summary("ROLLUP", FD.ROLLUP_DIR)
    phrase = f"{r['criteria_met']} of {r['criteria_total']}"
    assert f"{phrase} documented thresholds met" in (ROOT / "README.md").read_text(encoding="utf-8")
    assert phrase in (ROOT / "index.html").read_text(encoding="utf-8")


def test_governance_pack_present():
    g = ROOT / "governance"
    for name in (
        "model_inventory.json",
        "model_findings.csv",
        "evidence_ledger.csv",
        "data_dictionary.csv",
        "data_provenance_log.csv",
        "policy_change_log.csv",
        "correction_register.csv",
        "dq_rule_results.csv",
        "dq_scorecard.json",
        "environment_packages.csv",
    ):
        assert (g / name).stat().st_size > 50, name
    for name in ("pipeline_config.json", "data_contract.json", "dq_rules.json"):
        assert json.loads((ROOT / "config" / name).read_text(encoding="utf-8")), name
