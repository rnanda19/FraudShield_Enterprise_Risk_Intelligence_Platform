#!/usr/bin/env python3
"""Build every per-stage report pack, the executive roll-up, the governance pack and the platform config.

One feed per unit (``src/reporting/feeds.py``, read ONLY from the notebooks' saved results) renders Word, Excel,
PowerPoint, PDF, interactive offline HTML and a Power BI pack with ``src/reporting/exec_report.py`` (vendored from
Corporate Credit Risk IQ, ADR 0002). Every format carries the feed's same-truth SHA-256.

    python scripts/build_reports.py            # write everything
    python scripts/build_reports.py --check    # CI: fail if any feed, summary, card, README or governance file
                                               # is out of date with the saved results (binary formats are not
                                               # byte-reproducible, so they are checked by tests instead)
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from reporting import feeds as FD  # noqa: E402

FORMATS = [
    ("Interactive HTML", "html", "html", "open"),
    ("PDF", "pdf", "pdf", "open"),
    ("Word", "word", "docx", "download"),
    ("Excel", "excel", "xlsx", "download"),
    ("PowerPoint", "powerpoint", "pptx", "download"),
]


def report_paths(code: str, folder: str) -> dict[str, Any]:
    r = ROOT / folder / "reports"
    stem = f"{code}_Executive_Report"
    return {
        "word": r / "word" / f"{stem}.docx",
        "excel": r / "excel" / f"{stem}.xlsx",
        "pptx": r / "powerpoint" / f"{stem}.pptx",
        "pdf": r / "pdf" / f"{stem}.pdf",
        "html": r / "html" / f"{stem}.html",
        "powerbi_dir": r / "powerbi",
        "pbix_name": f"{code}_Power_BI_Dashboard.pbix",
        "charts": r / "charts",
    }


def _json(obj: Any) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False, default=str) + "\n"


def _csv(rows: list[dict], cols: list[str]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({c: r.get(c, "") for c in cols})
    return buf.getvalue()


# ------------------------------------------------------------------------------------------------ charts
def render_charts(feed: dict, out: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out.mkdir(parents=True, exist_ok=True)
    pal = ["#0e7490", "#7c3aed", "#22d3ee", "#a78bfa"]
    for c in feed.get("chart_specs", []):
        fig, ax = plt.subplots(figsize=(8, 4.2), dpi=130)
        cats = [str(x) for x in c["categories"]]
        if c["kind"] == "pie":
            ax.pie(c["series"][0]["data"], labels=cats, colors=pal, wedgeprops={"width": 0.45}, autopct="%d")
        elif c["kind"] == "hbar":
            y = range(len(cats))
            ax.barh(list(y), c["series"][0]["data"], color=pal[0])
            ax.set_yticks(list(y), cats)
            ax.invert_yaxis()
            if c.get("markLine") is not None:
                ax.axvline(c["markLine"], color="#c53030", ls="--", lw=1.2, label=f"limit {c['markLine']}")
                ax.legend(frameon=False)
        else:
            n = len(c["series"])
            w = 0.8 / n
            for j, s in enumerate(c["series"]):
                xs = [i + (j - (n - 1) / 2) * w for i in range(len(cats))]
                if c["kind"] == "line":
                    ax.plot(range(len(cats)), s["data"], marker="o", color=pal[j % 4], label=s["name"])
                else:
                    ax.bar(xs, s["data"], width=w, color=pal[j % 4], label=s["name"])
            ax.set_xticks(range(len(cats)), cats, rotation=0 if len(cats) < 6 else 20)
            if n > 1:
                ax.legend(frameon=False)
            if c.get("unit"):
                ax.set_ylabel(c["unit"])
        ax.set_title(c["title"], loc="left", fontsize=11, color="#0b1f3a", fontweight="bold")
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        fig.text(0.01, 0.01, c.get("sub", ""), fontsize=7, color="#4b5568")
        fig.tight_layout(rect=(0, 0.04, 1, 1))
        fig.savefig(out / c["file"])
        plt.close(fig)


# ------------------------------------------------------------------------------------------------ per unit
def prepare(feed: dict) -> dict:
    """Finish a feed: same-truth stamp, chart paths, HTML payload, Power BI guide."""
    FD.stamp(feed)
    paths = report_paths(feed["code"], feed["unit"])
    feed["html"] = FD._html(
        feed,
        [{k: v for k, v in c.items() if k != "file"} for c in feed.get("chart_specs", [])],
        [k for k in feed["tables"] if k != "criteria"],
    )
    for s in feed["sections"]:
        s["charts"] = [str(paths["charts"] / c) for c in s.get("charts", [])]
    feed["powerbi_guide"] = (
        f"# {feed['code']} Power BI build guide\n\n"
        f"`{feed['code']}_Power_BI_Dashboard.pbix` is an EMPTY PLACEHOLDER - open Power BI Desktop, build the pages "
        "below from the CSV files in `data/`, and save the dashboard over the placeholder.\n\n"
        "## Star schema\n"
        f"- Fact: `{feed['code']}_criteria.csv` (one row per documented threshold: threshold, observed, status)\n"
        f"- Fact: `{feed['code']}_kpis.csv` (indicator, value, note) - the same values as every other format\n"
        f"- Dimensions / detail: the other `{feed['code']}_*.csv` tables, one per report table\n"
        f"- `{feed['code']}_same_truth.csv` - the feed's SHA-256; show it in a card on every page\n\n"
        "## Pages\n1. Overview - KPI cards, verdict, criteria met (card) and a criteria table with a status slicer.\n"
        "2. Detail - one page per table with its bar chart.\n"
    )
    return feed


def render_unit(feed: dict) -> dict[str, Path]:
    import matplotlib

    from reporting import exec_report as XR

    matplotlib.rcParams["pdf.fonttype"] = (
        42  # embed TrueType so PDF text (€, ≈) can be extracted and searched
    )
    p = report_paths(feed["code"], feed["unit"])
    render_charts(feed, p["charts"])
    for k in ("word", "excel", "pptx", "pdf", "html"):
        p[k].parent.mkdir(parents=True, exist_ok=True)
    xlsx_charts = feed.get("excel_charts")
    written = {
        "word": XR.write_word(feed, p["word"]),
        "excel": XR.write_excel(feed, p["excel"], None, xlsx_charts),
        "pptx": XR.write_pptx(feed, p["pptx"]),
        "pdf": XR.write_pdf(feed, p["pdf"]),
        "html": XR.write_html(feed, p["html"], template="fraudshield_report.html"),
    }
    XR.write_powerbi(feed, p["powerbi_dir"], None, p["pbix_name"])
    return written


def live(folder: str, rel: str) -> str:
    return f"{FD.PAGES}/{folder}/reports/{rel}"


def reports_readme(feed: dict) -> str:
    code, folder = feed["code"], feed["unit"]
    stem = f"{code}_Executive_Report"
    lines = [
        f"# {code} reports",
        "",
        f"**[▶ Open the live interactive report]({live(folder, f'html/{stem}.html')})**  ",
        "GitHub shows HTML files as source code, so open the live report from the link above.",
        "",
        "| Format | File in this repository | On the live site |",
        "|---|---|---|",
    ]
    for name, sub, ext, act in FORMATS:
        rel = f"{sub}/{stem}.{ext}"
        lines.append(f"| {name} | [{rel}]({rel}) | [{act}]({live(folder, rel)}) |")
    pb = f"powerbi/{code}_Power_BI_Dashboard.pbix"
    lines.append(f"| Power BI (placeholder) | [{pb}]({pb}) | [download]({live(folder, pb)}) |")
    lines += [
        "",
        f"All formats come from one report feed and show the same numbers. Same truth - feed SHA-256 "
        f"`{feed['same_truth_sha256']}`.",
        "",
        "The `.pbix` is an empty placeholder: open it in Power BI Desktop and build the dashboard from `powerbi/data/` "
        f"with [the build guide](powerbi/{code}_PowerBI_build_guide.md). Charts in `charts/` are drawn from the saved "
        "results only.",
        "",
    ]
    return "\n".join(lines)


def model_card(feed: dict) -> str:
    lines = [
        f"# {feed['title']} - model card",
        "",
        f"*Generated by `scripts/build_reports.py` from the saved results; same truth - feed SHA-256 "
        f"`{feed['same_truth_sha256']}`.*",
        "",
        f"**Verdict:** {feed['verdict']}  ",
        f"**Notebooks:** {', '.join(feed['notebooks'])}  ",
        "**Model:** fraud-champion-v1.0.0 (CatBoost) - full card: [reports/nb2_results/model_card.md]"
        "(../../reports/nb2_results/model_card.md)",
        "",
        feed["headline"],
        "",
        "## Key indicators",
        "",
        "| Indicator | Value | Note | Source |",
        "|---|---|---|---|",
    ]
    lines += [f"| {k['label']} | **{k['value']}** | {k['note']} | `{k['source']}` |" for k in feed["kpis"]]
    lines += ["", f"## Documented thresholds ({feed['criteria_met']} of {feed['criteria_total']} met)", ""]
    lines += [
        "| ID | Criterion | Threshold | Observed | Status | Documented in |",
        "|---|---|---|---|---|---|",
    ]
    lines += [
        f"| {c['id']} | {c['criterion']} | {c['threshold']} | {c['observed']} | "
        f"{'✅ Pass' if c['status'] == 'Pass' else '❌ Fail'} | `{c['documented_in']}` |"
        for c in feed["criteria"]
    ]
    lines += ["", "## Assumptions and limitations", ""] + [f"- {a}" for a in feed["assumptions"]] + [""]
    return "\n".join(lines)


def unit_readme(feed: dict) -> str:
    code, folder = feed["code"], feed["unit"]
    nb_links = ", ".join(f"[`{Path(n).name}`](../notebooks/)" for n in feed["notebooks"])
    return "\n".join(
        [
            f"# {feed['title']}",
            "",
            feed["subtitle"] + ".",
            "",
            f"**Verdict:** {feed['verdict']} · **{feed['criteria_met']} of {feed['criteria_total']} "
            f"{FD.CRITERIA_LABEL} met** · [▶ live report]({live(folder, f'html/{code}_Executive_Report.html')})",
            "",
            feed["headline"],
            "",
            "| Folder | Contents |",
            "|---|---|",
            f"| `config/` | `{code}_policy.json` - the documented thresholds this stage is scored against, with citations |",
            f"| `artifacts/` | `{code}_summary.json` (KPIs + scorecard + feed hash) and `SOURCES.md` - the saved results it reads |",
            f"| `docs/` | `{code}_model_card.md` |",
            "| `models/` | pointer to the champion model (one model serves all stages) |",
            f"| `notebooks/` | pointer to {nb_links} in the top-level `notebooks/` folder |",
            "| `reports/` | Word, Excel, PowerPoint, PDF, HTML, Power BI pack and charts - [reports/README.md](reports/README.md) |",
            "",
            "Notebooks and their saved results stay in `notebooks/` and `reports/nbN_results/` so every existing link, the "
            "Prefect flow and the tests keep working; this folder maps to them (see `PROJECT_STRUCTURE.md`).",
            "",
        ]
    )


def unit_files(feed: dict) -> dict[Path, str]:
    code, folder = feed["code"], ROOT / feed["unit"]
    out = {
        folder / "README.md": unit_readme(feed),
        folder / "reports" / "README.md": reports_readme(feed),
        folder / "docs" / f"{code}_model_card.md": model_card(feed),
        folder
        / "artifacts"
        / f"{code}_summary.json": _json(
            {**FD.rollup_record(feed), "headline": feed["headline"], "sources": feed["sources"]}
        ),
        folder
        / "artifacts"
        / "SOURCES.md": "\n".join(
            [f"# {code} saved results (source of truth)", "", "This stage's feed reads only these files:", ""]
            + [f"- [`{s}`](../../{s})" for s in feed["sources"]]
            + [""]
        ),
        folder
        / "config"
        / f"{code}_policy.json": _json(
            {
                "unit": code,
                "criteria_label": FD.CRITERIA_LABEL,
                "note": "FraudShield never pre-registered (froze) criteria; each threshold below is already documented "
                "in the repository at 'documented_in'. Observed values live in artifacts/, not here.",
                "criteria": [
                    {k: c[k] for k in ("id", "criterion", "threshold", "documented_in")}
                    for c in feed["criteria"]
                ],
            }
        ),
        folder
        / "models"
        / "README.md": (
            "# Model\n\nFraudShield has one model, the CatBoost champion `fraud-champion-v1.0.0`, used by every stage:\n\n"
            "- notebook output: [`reports/nb1_results/champion_model.pkl`](../../reports/nb1_results/champion_model.pkl)\n"
            "- served copy with its SHA-256 sidecar: [`deployment/model/`](../../deployment/model/)\n"
        ),
        folder
        / "notebooks"
        / "README.md": "\n".join(
            [
                f"# {code} notebooks",
                "",
                "Kept in the top-level `notebooks/` folder (Prefect flow and links depend on it):",
                "",
            ]
            + [f"- [`notebooks/{n}`](../../notebooks/)" for n in sorted(_nb_names(feed))]
            + [""]
        ),
    }
    return out


def _nb_names(feed: dict) -> list[str]:
    nums = [Path(n).name for n in feed["notebooks"]]
    return [p.name for p in (ROOT / "notebooks").glob("*.ipynb") if p.name[:2] in nums]


# ------------------------------------------------------------------------------------------------ roll-up
def rollup_files(rfeed: dict, records: list[dict]) -> dict[Path, str]:
    d = ROOT / FD.ROLLUP_DIR
    out = {d / "artifacts" / f"{r['unit']}_rollup.json": _json(r) for r in records}
    out[d / "artifacts" / "99_Executive_Rollup_summary.json"] = _json(
        {
            "criteria_label": FD.CRITERIA_LABEL,
            "criteria_met": rfeed["criteria_met"],
            "criteria_total": rfeed["criteria_total"],
            "verdict": rfeed["verdict"],
            "per_unit": {
                r["unit"]: {
                    "met": r["criteria_met"],
                    "total": r["criteria_total"],
                    "sha256": r["same_truth_sha256"],
                }
                for r in records
            },
            "kpis": [{k: x[k] for k in ("label", "value", "note", "source")} for x in rfeed["kpis"]],
            "same_truth_sha256": rfeed["same_truth_sha256"],
        }
    )
    rr = reports_readme(rfeed)
    out[d / "reports" / "README.md"] = rr
    out[d / "README.md"] = "\n".join(
        [
            "# 99 - Executive roll-up",
            "",
            "Combines the four stages into one executive package. It **reads only the four stage roll-up feeds in "
            "`artifacts/` and recomputes nothing**; a test checks every roll-up figure equals the stage's own.",
            "",
            f"**{rfeed['criteria_met']} of {rfeed['criteria_total']} {FD.CRITERIA_LABEL} met** · {rfeed['verdict']}",
            "",
            "Built by `python scripts/build_reports.py` (the roll-up script; run after any notebook re-run).",
            "",
            "| Format | Content |",
            "|---|---|",
            "| `reports/word/` | Executive report: stages, open items, every stage KPI, SMART recommendations, Appendix A |",
            "| `reports/excel/` | Dashboard, recommendations, data source and every table with filters and native charts |",
            "| `reports/powerpoint/` | Executive deck with the data source on every slide |",
            "| `reports/pdf/` | Executive report in PDF |",
            "| `reports/html/` | Offline interactive dashboard: stage and status filters, search, light/dark theme |",
            "| `reports/powerbi/` | Empty `.pbix` placeholder, star-schema CSV tables and a build guide |",
            "| `reports/charts/` | Charts used in the reports |",
            "",
            "The original notebook 11/12 executive roll-up (PDF, deck, scorecard, Word) stays at "
            "`reports/nb11_results/` and `reports/nb12_results/`.",
            "",
        ]
    )
    return out


# ------------------------------------------------------------------------------------------------ governance + config
def governance_files(stage_feeds: list[dict], rfeed: dict) -> dict[Path, str]:
    g = ROOT / "governance"
    nb1, nb6, nb7, nb9 = FD.load(1), FD.load(6), FD.load(7), FD.load(9)
    out: dict[Path, str] = {}
    out[g / "model_inventory.json"] = _json(
        {
            "models": [
                {
                    "model_id": "fraud-champion-v1.0.0",
                    "name": "FraudShield card-fraud champion",
                    "algorithm": nb1["champion_name"],
                    "decision_threshold": nb1["threshold_result"]["threshold"],
                    "materiality_tier": nb6["model_tier"],
                    "tier_description": nb6["tier_description"],
                    "status": rfeed["verdict"],
                    "documented_thresholds_met": f"{rfeed['criteria_met']} of {rfeed['criteria_total']}",
                    "artifact": "deployment/model/ (SHA-256 sidecar checked before load)",
                    "notebooks": "01-13",
                    "data": "Kaggle mlg-ulb/creditcardfraud",
                    "registry": "mlops/register_model.py (alias follows the governance verdict)",
                }
            ]
        }
    )
    findings = []
    for f in stage_feeds:
        for c in f["criteria"]:
            if c["status"] != "Pass":
                findings.append(
                    {
                        "finding_id": f"F-{c['id']}",
                        "stage": f["code"],
                        "criterion": c["criterion"],
                        "observed": c["observed"],
                        "threshold": c["threshold"],
                        "status": "open",
                        "evidence": c["source"],
                        "documented_in": c["documented_in"],
                    }
                )
    for t in (1, 2, 3, 4):
        for row in nb9[f"tier{t}_rows"]:
            if str(row[-1]).strip().lower() != "pass":
                findings.append(
                    {
                        "finding_id": f"F-SO-T{t}-{len(findings) + 1:02d}",
                        "stage": "S3",
                        "criterion": row[0],
                        "observed": row[-1],
                        "threshold": "Pass",
                        "status": "open",
                        "evidence": FD.SRC[9],
                        "documented_in": "docs/governance_signoff_template.md",
                    }
                )
    cols = [
        "finding_id",
        "stage",
        "criterion",
        "observed",
        "threshold",
        "status",
        "evidence",
        "documented_in",
    ]
    out[g / "model_findings.csv"] = _csv(findings, cols)
    ledger = [
        {
            "unit": f["code"],
            "indicator": k["label"],
            "value": k["value"],
            "source_file": k["source"],
            "feed_sha256": f["same_truth_sha256"],
        }
        for f in stage_feeds + [rfeed]
        for k in f["kpis"]
    ]
    out[g / "evidence_ledger.csv"] = _csv(
        ledger, ["unit", "indicator", "value", "source_file", "feed_sha256"]
    )
    stats = nb7["data_quality_gate"]["column_stats"]
    dd = [
        {
            "column": "Time",
            "type": "float",
            "description": "Seconds since the first transaction in the dataset",
            "min": stats["Time"]["min"],
            "max": stats["Time"]["max"],
            "source": FD.SRC[7],
        }
    ]
    dd += [
        {
            "column": f"V{i}",
            "type": "float",
            "description": "Principal component (original field not published)",
            "min": "not saved",
            "max": "not saved",
            "source": "data/raw/README_DOWNLOAD_CSV.md",
        }
        for i in range(1, 29)
    ]
    dd += [
        {
            "column": "Amount",
            "type": "float",
            "description": "Transaction amount (EUR)",
            "min": stats["Amount"]["min"],
            "max": stats["Amount"]["max"],
            "source": FD.SRC[7],
        },
        {
            "column": "Class",
            "type": "int",
            "description": "1 = fraud, 0 = genuine",
            "min": 0,
            "max": 1,
            "source": FD.SRC[7],
        },
    ]
    out[g / "data_dictionary.csv"] = _csv(dd, ["column", "type", "description", "min", "max", "source"])
    prov = [
        {
            "step": "source",
            "what": "Kaggle mlg-ulb/creditcardfraud downloaded to data/raw/creditcard.csv (not committed)",
            "rows": nb1["dataset"]["rows"],
            "when": "",
            "evidence": "data/raw/README_DOWNLOAD_CSV.md",
        },
        {
            "step": "notebook 01 load",
            "what": f"{nb1['dataset']['rows']:,} rows, {nb1['dataset']['fraud_count']} frauds, "
            f"{nb1['dataset']['duplicates']['n_duplicate_rows']} duplicate rows retained",
            "rows": nb1["dataset"]["rows"],
            "when": "",
            "evidence": FD.SRC[1],
        },
    ]
    for h in FD.load(3):
        prov.append(
            {
                "step": "notebook 03 drift check",
                "what": f"tier {h['tier']}, any alert {h['any_alert']}",
                "rows": h["n_reference_rows"] + h["n_current_rows"],
                "when": h["timestamp_utc"],
                "evidence": FD.SRC[3],
            }
        )
    dqh = (ROOT / "reports/nb7_results/data_quality_history.jsonl").read_text(encoding="utf-8").splitlines()
    for line in dqh:
        if line.strip():
            h = json.loads(line)
            prov.append(
                {
                    "step": "notebook 07 data-quality gate",
                    "what": f"all checks passed {h.get('all_checks_passed')}",
                    "rows": h.get("n_rows", ""),
                    "when": h.get("timestamp_utc", ""),
                    "evidence": "reports/nb7_results/data_quality_history.jsonl",
                }
            )
    out[g / "data_provenance_log.csv"] = _csv(prov, ["step", "what", "rows", "when", "evidence"])
    pol = [
        {
            "change": "Operating threshold 0.5 -> cost-optimal",
            "old": "0.5",
            "new": f"{nb1['threshold_result']['threshold']:.4f}",
            "status": "adopted",
            "evidence": "docs/adr/0001-cost-optimal-threshold.md",
        },
        {
            "change": "Drift-monitoring tier",
            "old": str(nb6["retroactive_finding"]["nb3_tier_used_as_default"]),
            "new": str(nb6["retroactive_finding"]["recommended_tier_going_forward"]),
            "status": "recommended, awaiting the next real monitoring run",
            "evidence": FD.SRC[6],
        },
    ]
    out[g / "policy_change_log.csv"] = _csv(pol, ["change", "old", "new", "status", "evidence"])
    corr = [
        (
            "1.1.0",
            "README precision / recall",
            "69.64% / 82.52%",
            "69.5% / 82.9%",
            "README now reads the notebooks' saved results (final run)",
        ),
        (
            "1.1.0",
            "README savings vs no model",
            "€199,450.76 (≈ $231,203.32)",
            "€199,995.35 (≈ $231,834.61)",
            "same",
        ),
        ("1.1.0", "README p99 server latency", "0.38 ms", "0.97 ms", "same (latest notebook 04 run)"),
        (
            "1.1.0",
            "README models screened",
            "6-model screening",
            "5 models",
            "notebook 01 screened 5 (stage_a)",
        ),
        (
            "1.2.1",
            "First-run documents: precision",
            "69.64%",
            "69.51%",
            "first-run documents archived (reports/archive/)",
        ),
        ("1.2.1", "First-run documents: savings", "€199,450.76", "€199,995.35", "same"),
        ("1.2.1", "First-run documents: materiality tier", "Tier 1", "Tier 2", "same"),
    ]
    out[g / "correction_register.csv"] = _csv(
        [
            {"version": v, "figure": a, "old": o, "new": n, "why": w, "evidence": "CHANGELOG.md"}
            for v, a, o, n, w in corr
        ],
        ["version", "figure", "old", "new", "why", "evidence"],
    )
    dq = nb7["data_quality_gate"]
    out[g / "dq_rule_results.csv"] = _csv(
        [
            {
                "rule": k,
                "passed": v,
                "rows": dq["n_rows"],
                "run_utc": dq["timestamp_utc"],
                "evidence": FD.SRC[7],
            }
            for k, v in dq["checks"].items()
        ],
        ["rule", "passed", "rows", "run_utc", "evidence"],
    )
    out[g / "dq_scorecard.json"] = _json(
        {
            "rules": len(dq["checks"]),
            "passed": sum(dq["checks"].values()),
            "all_passed": dq["all_checks_passed"],
            "duplicate_rows": dq["duplicate_row_count_fresh"],
            "duplicate_rate": dq["duplicate_row_rate_fresh"],
            "run_utc": dq["timestamp_utc"],
            "source": FD.SRC[7],
        }
    )
    pk = []
    for req in ("requirements.txt", "requirements-reports.txt", "requirements-ops.txt"):
        for line in (ROOT / req).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith(("#", "-r")):
                name, _, ver = line.partition("==")
                pk.append({"file": req, "package": name, "pinned": ver or line[len(name) :]})
    out[g / "environment_packages.csv"] = _csv(pk, ["file", "package", "pinned"])
    out[g / "README.md"] = "\n".join(
        [
            "# Governance pack",
            "",
            "Generated by `scripts/build_reports.py` from the saved results only (Corporate Credit Risk IQ pattern).",
            "",
            "| File | What it holds |",
            "|---|---|",
            "| `model_inventory.json` | the one model, its tier, threshold, status and registry |",
            "| `model_findings.csv` | findings register: every documented threshold not met and every sign-off check not Pass |",
            "| `evidence_ledger.csv` | every headline number in every report -> the saved-results file it comes from |",
            "| `data_dictionary.csv` | the 31 input columns (ranges where notebook 07 saved them) |",
            "| `data_provenance_log.csv` | load, drift-check and data-quality runs with timestamps |",
            "| `policy_change_log.csv` | threshold and monitoring-tier changes |",
            "| `correction_register.csv` | figures corrected in releases 1.1.0 and 1.2.1 (old, new, why) |",
            "| `dq_rule_results.csv`, `dq_scorecard.json` | notebook 07 data-quality gate |",
            "| `environment_packages.csv` | pinned packages |",
            "",
        ]
    )
    return out


def config_files() -> dict[Path, str]:
    c = ROOT / "config"
    nb1 = FD.load(1)
    nb7 = FD.load(7)
    stats = nb7["data_quality_gate"]["column_stats"]
    cols = [{"name": "Time", "type": "float", "min": 0, "max": stats["Time"]["max"]}]
    cols += [{"name": f"V{i}", "type": "float"} for i in range(1, 29)]
    cols += [
        {"name": "Amount", "type": "float", "min": 0, "max": stats["Amount"]["max"]},
        {"name": "Class", "type": "int", "allowed": [0, 1]},
    ]
    return {
        c
        / "pipeline_config.json": _json(
            {
                "random_seed": nb1["run_metadata"]["random_seed"],
                "notebooks": sorted(p.name for p in (ROOT / "notebooks").glob("*.ipynb")),
                "results_dir": "reports/nbN_results/",
                "data_env_var": "FRAUDSHIELD_DATA",
                "decision_threshold": nb1["threshold_result"]["threshold"],
                "cost_model": {
                    "missed_fraud_multiplier": 4.41,
                    "false_alarm_pct_of_amount": 9.2,
                    "sources": ["LexisNexis True Cost of Fraud", "Aite-Novarica/Statista via Riskified"],
                },
                "eur_to_usd_rate": nb1["eur_to_usd_rate"],
                "units": {k: {"folder": v[0], "name": v[1], "notebooks": v[2]} for k, v in FD.UNITS.items()},
                "runtime": "src/runtime/nb_runtime.py (92% CPU/RAM caps, 10-minute / 20 s hold gated at 50 C)",
            }
        ),
        c
        / "data_contract.json": _json(
            {
                "dataset": "data/raw/creditcard.csv (Kaggle mlg-ulb/creditcardfraud)",
                "rows": nb1["dataset"]["rows"],
                "frauds": nb1["dataset"]["fraud_count"],
                "columns": cols,
                "evidence": ["data/raw/README_DOWNLOAD_CSV.md", FD.SRC[7]],
            }
        ),
        c
        / "dq_rules.json": _json(
            {
                "notebook_07_gate": list(nb7["data_quality_gate"]["checks"]),
                "notebook_02_gate_1": list(FD.load(2)["gate1_structural_checks"]),
                "evidence": [FD.SRC[7], FD.SRC[2]],
            }
        ),
    }


# ------------------------------------------------------------------------------------------------ main
def build(render: bool) -> dict[Path, str]:
    stage_feeds = [prepare(fn()) for fn in FD.STAGE_FEEDS.values()]
    records = [FD.rollup_record(f) for f in stage_feeds]
    rfeed = prepare(FD.feed_rollup(records))
    files: dict[Path, str] = {}
    for f in stage_feeds:
        files.update(unit_files(f))
    files.update(rollup_files(rfeed, records))
    files.update(governance_files(stage_feeds, rfeed))
    files.update(config_files())
    if render:
        for f in stage_feeds + [rfeed]:
            render_unit(f)
    return files


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="fail if any generated text file is out of date")
    a = ap.parse_args()
    files = build(render=not a.check)
    stale = [p for p, v in files.items() if not p.exists() or p.read_text(encoding="utf-8") != v]
    if a.check:
        if stale:
            print("out of date:", ", ".join(str(p.relative_to(ROOT)) for p in stale))
            print("run: python scripts/build_reports.py")
            sys.exit(1)
        print(f"report feeds, governance pack and config up to date ({len(files)} files)")
        return
    for p, v in files.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(v, encoding="utf-8")
    print(f"wrote {len(files)} text files and 5 report packs ({len(stale)} text files changed)")


if __name__ == "__main__":
    main()
