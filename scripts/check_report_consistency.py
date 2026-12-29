#!/usr/bin/env python3
"""Cross-format consistency check: every report shows the same headline numbers as the saved results.

The notebooks' JSON files in reports/nbN_results/ are the single source of truth. This script extracts the text of
every published format - HTML dashboards and pages, PDF, PowerPoint, Excel, Word, README, model card and the website
- and checks each headline KPI against that source:

    MATCH     the value appears, formatted as the reports format it
    MISSING   the format does not mention the value (reported; a failure only for a "required" format)
    CONFLICT  the format states a different value next to the same KPI label

    python scripts/check_report_consistency.py            # writes reports/consistency_report.md, exit 1 on problems
    python scripts/check_report_consistency.py --quiet

Requires: pypdf, python-pptx, python-docx, openpyxl, beautifulsoup4 (requirements-reports.txt).
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
NUM = r"[-+]?\d[\d,]*(?:\.\d+)?"


def load(rel: str) -> dict:
    return json.loads((REPORTS / rel).read_text(encoding="utf-8"))


# --------------------------------------------------------------------------------------------- text extraction
def text_of(path: Path) -> str:
    suf = path.suffix.lower()
    if suf in (".html", ".htm"):
        from bs4 import BeautifulSoup

        raw = path.read_text(encoding="utf-8", errors="ignore")
        soup = BeautifulSoup(raw, "html.parser")
        for t in soup(["style"]):
            t.decompose()
        # the dashboards render KPI values from embedded JavaScript data, so the script text counts too
        scripts = " ".join(t.get_text(" ") for t in soup.find_all("script"))
        scripts = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), scripts)  # JSON escapes
        return html.unescape(soup.get_text(" ") + " " + scripts)
    if suf == ".pdf":
        from pypdf import PdfReader

        return " ".join((p.extract_text() or "") for p in PdfReader(str(path)).pages)
    if suf == ".pptx":
        from pptx import Presentation

        out = []
        for slide in Presentation(str(path)).slides:
            for shp in slide.shapes:
                if shp.has_text_frame:
                    out.append(shp.text_frame.text)
                if getattr(shp, "has_table", False) and shp.has_table:
                    out += [c.text for r in shp.table.rows for c in r.cells]
        return " ".join(out)
    if suf == ".docx":
        import docx

        d = docx.Document(str(path))
        out = [p.text for p in d.paragraphs]
        out += [c.text for t in d.tables for r in t.rows for c in r.cells]
        return " ".join(out)
    if suf == ".xlsx":
        from openpyxl import load_workbook

        wb = load_workbook(str(path), data_only=True, read_only=True)
        out = []
        for ws in wb.worksheets:
            for row in ws.iter_rows(values_only=True):
                out += [_cell(v) for v in row if v is not None]
        return " ".join(out)
    return path.read_text(encoding="utf-8", errors="ignore")


def _cell(v) -> str:
    """Excel keeps raw numbers: render them the ways a reader would see them."""
    if isinstance(v, float):
        forms = {f"{v}", f"{v:.4f}", f"{v:.3f}", f"{v:.2f}", f"{v:,.2f}"}
        if 0 < abs(v) <= 1:
            forms |= {f"{v * 100:.2f}%", f"{v * 100:.1f}%"}
        return " ".join(forms)
    return str(v)


def norm(s: str) -> str:
    s = s.replace("\u00a0", " ").replace("\u2009", " ").replace("\u202f", " ")
    return re.sub(r"\s+", " ", s)


# --------------------------------------------------------------------------------------------- KPI definitions
@dataclass
class Kpi:
    """A headline figure. `patterns` capture the number a report states for this KPI (group 1, optional group 2 =
    K/M suffix); `scale` converts the captured number to the source unit (100 for percentages)."""

    name: str
    value: float
    accepted: list[str]  # renderings that count as a MATCH (formatted, and the raw form dashboards embed)
    patterns: list[str]
    tolerance: float
    scale: float = 1.0
    also_valid: list[float] = field(
        default_factory=list
    )  # other real values the same words legitimately describe
    headline: bool = True


def _raw(v: float) -> list[str]:
    s = repr(float(v))
    return [s[: s.index(".") + 5]] if "." in s and len(s) > 6 else []


def kpis() -> list[Kpi]:
    nb1 = load("nb1_results/nb1_final_results.json")
    nb4 = load("nb4_results/nb4_serving_report.json")
    nb6 = load("nb6_results/nb6_model_tiering_matrix.json")
    nb9 = load("nb9_results/nb9_report.json")
    champ = nb1["champion_name"]
    cv = nb1["stage_b"][champ]["mean_pr_auc"]
    (_tn, fp), (fn, tp) = nb1["confusion_matrix"]
    p, r = nb1["real_precision"], nb1["real_recall"]
    eur, usd = nb1["savings_vs_no_model"], nb1["savings_vs_no_model_usd"]
    cost = {x["Scenario"].split(" (")[0]: x["Total Cost (EUR)"] for x in nb1["financial_impact"]}
    c_opt = next(v for k, v in cost.items() if k.startswith("Cost-optimal"))
    vs_naive = cost["Naive 0.5 threshold"] - c_opt
    rate = nb1["eur_to_usd_rate"]
    thr = nb1["threshold_result"]["threshold"]
    lat = nb4["latency_sla_ms"]
    p99 = lat["server_reported"]["p99"]
    rows = [r_ for k_, v_ in nb9.items() if k_.startswith("tier") and k_.endswith("_rows") for r_ in v_]
    passed, total = sum(1 for r_ in rows if str(r_[-1]).strip().lower() == "pass"), len(rows)
    n_models = len(nb1["stage_a"])
    fraud = tp + fn
    other_auc = [m["mean_pr_auc"] for m in nb1["stage_b"].values()] + list(
        nb1["stage_b"][champ]["fold_pr_auc"]
    )
    not_gap = r"(?:(?!\bgap\b|\bdrop\b|\btemporal\b|out-of-time)[^0-9%\n])"
    return [
        Kpi(
            "Precision",
            p,
            [f"{p:.2%}", f"{p:.1%}", f"{p:.4f}", *_raw(p)],
            [rf"\bprecision\b{not_gap}{{0,22}}?(\d{{1,3}}\.\d+)\s*%"],
            0,
            100,
        ),
        Kpi(
            "Recall",
            r,
            [f"{r:.2%}", f"{r:.1%}", f"{r:.4f}", *_raw(r)],
            [
                rf"(?<!/ )(?<!/)\brecall\b{not_gap}{{0,22}}?(\d{{1,3}}\.\d+)\s*%",
                r"precision\s*/\s*recall[^0-9%\n]{0,22}?\d{1,3}\.\d+\s*%\s*/\s*(\d{1,3}\.\d+)\s*%",
            ],
            0,
            100,
        ),
        Kpi(
            "CV PR-AUC (champion)",
            cv,
            [f"{cv:.3f}", f"{cv:.4f}"],
            [rf"(?:\bCV\b|cross[- ]validat\w*){not_gap}{{0,25}}?PR[- ]?AUC[\s:=(]{{0,4}}(0\.\d{{3,}})"],
            0,
            also_valid=other_auc,
        ),
        Kpi(
            "Out-of-time PR-AUC",
            nb1["temporal_pr_auc"],
            [f"{nb1['temporal_pr_auc']:.3f}"],
            [
                r"(?:temporal|out[- ]of[- ]time)(?:(?!\bgap\b|\bCV\b)[^0-9\n]){0,30}?PR[- ]?AUC[\s:=(]{0,4}(0\.\d{3,})"
            ],
            0,
        ),
        Kpi(
            "Cost-optimal threshold",
            thr,
            [f"{thr:.4f}", f"{thr:.3f}", *_raw(thr)],
            [r"(?<!@ )(?:cost[- ]optimal|operating|decision)\s+threshold[\s:=(≈]{0,4}(0\.\d{2,8})"],
            0,
            also_valid=[0.5],
        ),
        Kpi(
            "Savings vs no model (EUR)",
            eur,
            [f"{eur:,.2f}", f"{eur:,.0f}", f"{eur / 1e3:.1f}K", str(int(eur))],
            [
                r"sav\w*(?:(?!additional|naive|0\.5)[^€0-9\n]){0,40}?(?:€|EUR)\s?(\d[\d,]*(?:\.\d+)?)\s*(K|M)?\b"
            ],
            0,
            also_valid=[vs_naive],
        ),
        Kpi(
            "Savings vs no model (USD)",
            usd,
            [f"{usd:,.2f}", f"{usd:,.0f}", f"{usd / 1e3:.1f}K", str(int(usd))],
            [
                r"sav\w*(?:(?!additional|naive|0\.5)[^$0-9\n]){0,40}?(?:\$|USD)\s?(\d[\d,]*(?:\.\d+)?)\s*(K|M)?\b"
            ],
            0,
            also_valid=[vs_naive * rate],
            headline=False,
        ),
        Kpi(
            "Frauds caught",
            tp,
            [f"{tp} of {fraud}", f"{tp}/{fraud}", f"{tp}"],
            [
                rf"(\d[\d,]*)\s*(?:of|/)\s*{fraud}\s+(?:real\s+)?frauds?\s+(?:caught|detected)",
                r"frauds?\s+(?:caught|detected)\s*[:=]\s*(\d[\d,]*)",
                r"true\s+positives?\s*(?:\(TP\))?\s*[:=]?\s*(\d[\d,]*)\b",
            ],
            0,
            headline=False,
        ),
        Kpi(
            "False alarms",
            fp,
            [f"{fp:,}"],
            [
                r"(\d[\d,]*)\s+(?:real\s+)?false\s+(?:alarms?|positives?)\b",
                r"false\s+(?:alarms?|positives?)\s*(?:\(FP\))?\s*[:=]?\s*(\d[\d,]*)\b(?!\s*(?:%|/|per\b|in\b))",
            ],
            0,
            headline=False,
        ),
        Kpi(
            "p99 latency (ms)",
            p99,
            [f"{p99:.2f}", f"{p99:.3f}", *_raw(p99)],
            [r"\bp99\b(?:\s+latency)?[\s:=]{0,4}(\d+(?:\.\d+)?)\s*ms"],
            0,
            also_valid=[lat["client_round_trip"]["p99"]],
        ),
        Kpi(
            "Materiality tier",
            nb6["model_tier"],
            [f"Tier {nb6['model_tier']}"],
            [
                r"(?:materiality|model)\s+tier\s*(?:\(NB6\))?\s*[:=]?\s*(?:tier\s+)?(\d)\b(?!\s*(?:checks?|rows?))"
            ],
            0,
            headline=False,
        ),
        Kpi(
            "Governance sign-off passes",
            passed,
            [f"{passed}/{total}", f"{passed} / {total}", f"{passed} of {total}"],
            [
                rf"(\d+)\s*(?:/|of)\s*{total}\b(?:\s+governance\s+sign-off)?\s+checks?\s+(?:pass|backed)",
                rf"\bpass\w*\s*[:=]?\s*(\d+)\s*/\s*{total}\b",
            ],
            0,
            headline=False,
        ),
        Kpi(
            "Models screened",
            n_models,
            [f"{n_models}-model", f"{n_models} models", f"{n_models} real candidates"],
            [
                r"\b(\d+)-model\b",
                r"\b(\d+)\s+(?:real\s+)?candidates\b",
                r"\b(\d+)\s+models?\s+(?:screened|compared|benchmarked)",
            ],
            0,
            headline=False,
        ),
    ]


# --------------------------------------------------------------------------------------------- formats
def formats() -> list[tuple[str, Path, bool]]:
    """(label, path, required) - required formats must show every headline KPI."""
    f = [
        (
            "Command center (HTML, nb10)",
            REPORTS / "nb10_results" / "Fraud_Detection_Command_Center.html",
            True,
        ),
        (
            "World-class dashboard (HTML, nb13)",
            REPORTS / "nb13_results" / "Fraud_Detection_WorldClass_Dashboard.html",
            True,
        ),
        (
            "Executive roll-up (PDF, nb11)",
            REPORTS / "nb11_results" / "Fraud_Detection_Executive_Rollup_Report.pdf",
            True,
        ),
        (
            "Executive deck (PPTX, nb11)",
            REPORTS / "nb11_results" / "Fraud_Detection_Executive_Rollup_Deck.pptx",
            True,
        ),
        (
            "Scorecard (XLSX, nb11)",
            REPORTS / "nb11_results" / "Fraud_Detection_Executive_Rollup_Scorecard.xlsx",
            False,
        ),
        (
            "Executive report (DOCX, nb12)",
            REPORTS / "nb12_results" / "Fraud_Detection_Ultimate_Executive_Report.docx",
            True,
        ),
        ("Model card (HTML, nb2)", REPORTS / "nb2_results" / "model_card.html", False),
        ("Model card (MODEL_CARD.md)", ROOT / "MODEL_CARD.md", False),
        ("README", ROOT / "README.md", True),
        ("Website (index.html)", ROOT / "index.html", True),
    ]
    for extra in (
        sorted(REPORTS.glob("*.docx")) + sorted(REPORTS.glob("*.xlsx")) + sorted(REPORTS.glob("*.pdf"))
    ):
        f.append((f"{extra.name} (reports/)", extra, False))
    # the per-stage and roll-up packs (scripts/build_reports.py): every format is scanned for contradicting values
    for code, folder in UNIT_PACKS:
        for label, path in pack_formats(code, folder):
            f.append((f"{code} {label}", path, False))
    # reports/archive/ holds superseded first-run documents, kept for provenance and deliberately not checked
    return [x for x in f if x[1].exists()]


UNIT_PACKS = [
    ("S1", "S1_Model_Build"),
    ("S2", "S2_Validation_Monitoring"),
    ("S3", "S3_Governance"),
    ("S4", "S4_Executive_Reporting"),
    ("ROLLUP", "99_Executive_Rollup"),
]


def pack_formats(code: str, folder: str) -> list[tuple[str, Path]]:
    r = ROOT / folder / "reports"
    s = f"{code}_Executive_Report"
    return [
        ("HTML", r / "html" / f"{s}.html"),
        ("PDF", r / "pdf" / f"{s}.pdf"),
        ("Word", r / "word" / f"{s}.docx"),
        ("Excel", r / "excel" / f"{s}.xlsx"),
        ("PowerPoint", r / "powerpoint" / f"{s}.pptx"),
        ("Power BI KPIs", r / "powerbi" / "data" / f"{code}_kpis.csv"),
        ("Model card", ROOT / folder / "docs" / f"{code}_model_card.md"),
    ]


def _unit_summary(code: str, folder: str) -> dict:
    if code == "ROLLUP":
        return json.loads(
            (ROOT / folder / "artifacts" / "99_Executive_Rollup_summary.json").read_text("utf-8")
        )
    return json.loads((ROOT / folder / "artifacts" / f"{code}_summary.json").read_text("utf-8"))


def check_units(texts: dict[str, str]) -> tuple[list[str], int]:
    """Per stage: every KPI of the stage's feed (artifacts/<code>_summary.json, built from the saved results) must
    appear in every format of its pack, and every format must carry the feed's same-truth hash. The roll-up's per-stage
    figures must equal each stage's own. Returns (markdown lines, number of failures)."""
    lines = ["", "## Per-stage report packs (one feed -> every format)", ""]
    fails = 0
    sums = {c: _unit_summary(c, f) for c, f in UNIT_PACKS if (ROOT / f / "artifacts").exists()}
    if not sums:
        return lines + ["No per-stage packs found."], 0
    for code, folder in UNIT_PACKS:
        if code not in sums:
            continue
        s = sums[code]
        fm = [(lab, p) for lab, p in pack_formats(code, folder) if p.exists()]
        lines += [
            f"### {code} ({folder})",
            "",
            "| KPI | Value | " + " | ".join(lab for lab, _ in fm) + " |",
            "|---|---|" + "---|" * len(fm),
        ]
        for k in s["kpis"]:
            row = []
            for lab, p in fm:
                ok = norm(str(k["value"])) in texts[f"{code} {lab}"]
                fails += 0 if ok else 1
                row.append("✅" if ok else "❌ missing")
            lines.append(f"| {k['label']} | {k['value']} | " + " | ".join(row) + " |")
        hrow = []
        for lab, p in fm:
            ok = s["same_truth_sha256"] in texts[f"{code} {lab}"] or lab in ("Power BI KPIs", "Model card")
            if lab == "Power BI KPIs":
                sp = p.parent / f"{code}_same_truth.csv"
                ok = sp.exists() and s["same_truth_sha256"] in sp.read_text("utf-8")
            if lab == "Model card":
                ok = s["same_truth_sha256"] in texts[f"{code} {lab}"]
            fails += 0 if ok else 1
            hrow.append("✅" if ok else "❌")
        lines += [f"| same-truth SHA-256 | `{s['same_truth_sha256'][:12]}…` | " + " | ".join(hrow) + " |", ""]
    if "ROLLUP" in sums:
        r = sums["ROLLUP"]
        bad = []
        for code, v in r["per_unit"].items():
            u = sums.get(code)
            if not u or (v["met"], v["total"], v["sha256"]) != (
                u["criteria_met"],
                u["criteria_total"],
                u["same_truth_sha256"],
            ):
                bad.append(code)
        met = sum(sums[c]["criteria_met"] for c in r["per_unit"])
        tot = sum(sums[c]["criteria_total"] for c in r["per_unit"])
        if (met, tot) != (r["criteria_met"], r["criteria_total"]):
            bad.append("total")
        unit_vals = {(k["label"], k["value"]) for c in r["per_unit"] for k in sums[c]["kpis"]}
        for k in r["kpis"][1:]:
            if (k["label"], k["value"]) not in unit_vals:
                bad.append(k["label"])
        fails += len(bad)
        lines += [
            f"**Roll-up equals stages:** {'✅ yes' if not bad else '❌ differs: ' + ', '.join(bad)} - "
            f"{r['criteria_met']} of {r['criteria_total']} documented thresholds met.",
            "",
        ]
    return lines, fails


# --------------------------------------------------------------------------------------------- checking
@dataclass
class Cell:
    status: str
    detail: str = ""
    conflicts: list[str] = field(default_factory=list)


def check(kpi: Kpi, text: str) -> Cell:
    found = any(a and a in text for a in kpi.accepted)
    conflicts = []
    valid = [kpi.value, *kpi.also_valid]
    for pat in kpi.patterns:
        for m in re.finditer(pat, text, flags=re.I):
            try:
                v = float(m.group(1).replace(",", "")) / kpi.scale
            except (ValueError, IndexError):
                continue
            suffix = (m.group(2) or "") if m.re.groups >= 2 else ""
            mult = {"K": 1e3, "M": 1e6}.get(suffix.upper(), 1.0)
            v *= mult
            token = m.group(1).replace(",", "")
            decimals = len(token.split(".")[1]) if "." in token else 0
            # a value is consistent if it is the source value rounded (or truncated) to the decimals the report printed
            tol = (
                max(kpi.tolerance, (10 ** (-decimals) if decimals else 0.5) * mult / kpi.scale) + 1e-12
            )  # rounded or truncated
            if any(abs(v - x) <= tol for x in valid):
                found = True
                continue
            ctx = norm(text[max(0, m.start() - 30) : m.end() + 30]).strip()
            conflicts.append(f"`{m.group(0).strip()[:60]}` in “…{ctx[:110]}…”")
    if conflicts:
        return Cell("CONFLICT", conflicts=sorted(set(conflicts)))
    return Cell("MATCH" if found else "MISSING")


def run(quiet: bool = False) -> int:
    ks = kpis()
    fs = formats()
    texts = {}
    for label, path, _ in fs:
        try:
            texts[label] = norm(text_of(path))
        except Exception as exc:  # noqa: BLE001 - an unreadable report is itself a finding
            texts[label] = ""
            print(f"could not read {path}: {exc}", file=sys.stderr)
    grid = {(k.name, f[0]): check(k, texts[f[0]]) for k in ks for f in fs}
    n_conf = sum(c.status == "CONFLICT" for c in grid.values())
    req_missing = [
        (k.name, f[0])
        for k in ks
        for f in fs
        if f[2] and k.headline and grid[(k.name, f[0])].status == "MISSING"
    ]
    sym = {"MATCH": "✅", "MISSING": "·", "CONFLICT": "❌"}
    lines = [
        "# Cross-format consistency report",
        "",
        "Generated by `scripts/check_report_consistency.py`. Source of truth: the notebooks' saved results in",
        "`reports/nbN_results/`. ✅ value shown as in the results · `·` not mentioned · ❌ a different value is stated.",
        "",
        "| KPI | Source value | " + " | ".join(f[0] for f in fs) + " |",
        "|---|---|" + "---|" * len(fs),
    ]
    for k in ks:
        lines.append(
            f"| {k.name}{' (headline)' if k.headline else ''} | {k.accepted[0]} | "
            + " | ".join(sym[grid[(k.name, f[0])].status] for f in fs)
            + " |"
        )
    lines += [
        "",
        f"**{n_conf} conflict(s); {len(req_missing)} headline value(s) missing from a required format.**",
        "",
    ]
    if n_conf:
        lines += ["## Conflicts", ""]
        for (kn, fl), c in grid.items():
            for d in c.conflicts:
                lines.append(f"- **{kn}** in *{fl}*: {d}")
        lines.append("")
    if req_missing:
        lines += ["## Headline values missing from required formats", ""]
        lines += [f"- **{kn}** not shown in *{fl}*" for kn, fl in req_missing]
        lines.append("")
    unit_lines, unit_fails = check_units(texts)
    lines += unit_lines
    lines += [f"**Per-stage packs: {unit_fails} problem(s).**", ""]
    out = "\n".join(lines)
    (REPORTS / "consistency_report.md").write_text(out, encoding="utf-8")
    if not quiet:
        print(out)
    return 1 if (n_conf or req_missing or unit_fails) else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--quiet", action="store_true")
    sys.exit(run(ap.parse_args().quiet))
