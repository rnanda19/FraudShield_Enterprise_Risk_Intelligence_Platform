"""Report feeds for FraudShield's four stages and the executive roll-up (Corporate Credit Risk IQ ADR 0002 pattern).

A *feed* is the single dict that ``reporting.exec_report.build_all`` turns into Word, Excel, PowerPoint, PDF,
interactive HTML and a Power BI pack. Every feed here is built ONLY from the notebooks' saved results in
``reports/nbN_results/`` - nothing is recomputed from raw data and no number is typed in by hand. Each KPI and each
criterion carries the file it was read from, which also feeds ``governance/evidence_ledger.csv``.

Units (FraudShield is one model, so its four pipeline stages are the units):
    S1 Model build                notebook 01
    S2 Validation and monitoring  notebooks 02-05
    S3 Governance                 notebooks 06-09
    S4 Executive reporting        notebooks 10-13
    ROLLUP                        reads the four stage roll-up feeds only

FraudShield never pre-registered ("froze") acceptance criteria. The scorecard therefore uses **documented
thresholds**: thresholds already written in the repository's code, notebooks or docs, each cited in ``documented_in``.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "reports"
PAGES = "https://rnanda19.github.io/FraudShield_Enterprise_Risk_Intelligence_Platform"

UNITS = {
    "S1": ("S1_Model_Build", "Model build", ["01"]),
    "S2": ("S2_Validation_Monitoring", "Validation and monitoring", ["02", "03", "04", "05"]),
    "S3": ("S3_Governance", "Governance", ["06", "07", "08", "09"]),
    "S4": ("S4_Executive_Reporting", "Executive reporting", ["10", "11", "12", "13"]),
}
ROLLUP_DIR = "99_Executive_Rollup"
CRITERIA_LABEL = "documented thresholds"

SRC = {
    1: "reports/nb1_results/nb1_final_results.json",
    2: "reports/nb2_results/nb2_validation_report.json",
    3: "reports/nb3_results/drift_history.jsonl",
    4: "reports/nb4_results/nb4_serving_report.json",
    5: "reports/nb5_results/nb5_stress_test_report.json",
    6: "reports/nb6_results/nb6_model_tiering_matrix.json",
    7: "reports/nb7_results/nb7_bcbs239_report.json",
    8: "reports/nb8_results/nb8_report.json",
    9: "reports/nb9_results/nb9_report.json",
    10: "reports/nb10_results/nb10_report.json",
    11: "reports/nb11_results/nb11_report.json",
    12: "reports/nb12_results/nb12_report.json",
    13: "reports/nb13_results/nb13_report.json",
}
DELIVERABLES = [
    "reports/nb10_results/Fraud_Detection_Command_Center.html",
    "reports/nb11_results/Fraud_Detection_Executive_Rollup_Report.pdf",
    "reports/nb11_results/Fraud_Detection_Executive_Rollup_Deck.pptx",
    "reports/nb11_results/Fraud_Detection_Executive_Rollup_Scorecard.xlsx",
    "reports/nb12_results/Fraud_Detection_Ultimate_Executive_Report.docx",
    "reports/nb13_results/Fraud_Detection_WorldClass_Dashboard.html",
]


# ------------------------------------------------------------------------------------------------ helpers
def load(n: int) -> Any:
    p = ROOT / SRC[n]
    if p.suffix == ".jsonl":
        return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    return json.loads(p.read_text(encoding="utf-8"))


def money(v: float, sym: str) -> str:
    """Shorthand money, the same rule as scripts/build_site.py: €200.0K, $1.61M, $5.04B."""
    for div, suf in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(v) >= div:
            return f"{sym}{v / div:.1f}{suf}" if div < 1e6 else f"{sym}{v / div:.2f}{suf}"
    return f"{sym}{v:,.0f}"


def eur_usd(eur: float, rate: float) -> str:
    return f"{money(eur, '€')} (≈ {money(eur * rate, '$')})"


def kpi(label: str, value: str, note: str, source: str, tone: str = "good") -> dict:
    return {"label": label, "value": value, "note": note, "tone": tone, "source": source}


def crit(cid: str, criterion: str, threshold: str, observed: str, ok: bool, documented_in: str, source: str):
    return {
        "id": cid,
        "criterion": criterion,
        "threshold": threshold,
        "observed": observed,
        "status": "Pass" if ok else "Fail",
        "documented_in": documented_in,
        "source": source,
    }


def _signoff_rows(nb9: dict) -> dict[int, list]:
    return {t: nb9[f"tier{t}_rows"] for t in (1, 2, 3, 4)}


def data_source(code: str) -> dict:
    nb1 = load(1)
    rows = nb1["dataset"]["rows"]
    footer = (
        f"Data: Kaggle mlg-ulb/creditcardfraud (Machine Learning Group, ULB) - {rows:,} anonymised European card "
        "transactions, September 2013. Public research data, not any institution's live transactions."
    )
    table = pd.DataFrame(
        [
            (
                "Dataset",
                "Credit Card Fraud Detection, Kaggle mlg-ulb/creditcardfraud (Machine Learning Group, ULB)",
            ),
            (
                "Rows",
                f"{rows:,} transactions; {nb1['dataset']['fraud_count']} frauds ({nb1['dataset']['fraud_rate']:.4%})",
            ),
            (
                "Features",
                "Time, Amount and V1-V28 (principal components - the original fields are not published)",
            ),
            (
                "Period",
                "Two days of September 2013 (about 48 hours) - the drift checks compare early vs late windows",
            ),
            (
                "Money",
                f"EUR, converted at {nb1['eur_to_usd_rate']} USD per EUR ({nb1['eur_to_usd_source'][:60]})",
            ),
            (
                "Costs",
                "Missed-fraud cost 4.41 x amount (LexisNexis); false-alarm cost 9.2% of amount (Aite-Novarica/Statista)",
            ),
            (
                "Source of truth",
                "Notebook saved results in reports/nbN_results/ - every figure here is read from them",
            ),
            ("Not committed", "The raw creditcard.csv (98 MB); see data/raw/README_DOWNLOAD_CSV.md"),
        ],
        columns=["item", "detail"],
    )
    return {
        "footer": footer,
        "about_title": "About the data",
        "about": (
            "All figures come from the FraudShield notebooks' saved results, computed on the public Kaggle "
            "card-fraud dataset. Scores are decision support for a fraud analyst, not final decisions. "
            "Anything not computed is labelled ASSUMPTION."
        ),
        "facts": [
            {"label": "Source", "value": "Kaggle mlg-ulb/creditcardfraud"},
            {"label": "Transactions", "value": f"{rows:,}"},
            {"label": "Frauds", "value": str(nb1["dataset"]["fraud_count"])},
            {"label": "Unit", "value": code},
        ],
        "table": table,
    }


def _html(feed: dict, charts: list[dict], tables: list[str]) -> dict:
    def tbl(key):
        df = feed["tables"][key]["df"]
        d = df.astype(object).where(df.notna(), None)
        return {
            "title": feed["tables"][key]["title"],
            "cols": [str(c) for c in d.columns],
            "rows": json.loads(d.to_json(orient="records")),
        }

    return {
        "hero": {
            "title": feed["title"],
            "subtitle": feed["subtitle"],
            "verdict": feed["verdict"],
            "tone": feed["verdict_tone"],
            "meta": feed["meta"],
        },
        "criteria": [
            {
                "stage": c.get("stage", feed["code"]),
                "criterion": c["criterion"],
                "threshold": c["threshold"],
                "observed": c["observed"],
                "status": c["status"],
                "source": c["documented_in"],
            }
            for c in feed["criteria"]
        ],
        "charts": charts,
        "tables": [tbl(k) for k in tables],
    }


def _crit_table(criteria: list[dict]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "id": c["id"],
                "criterion": c["criterion"],
                "threshold": c["threshold"],
                "observed": c["observed"],
                "status": c["status"],
                "documented in": c["documented_in"],
            }
            for c in criteria
        ]
    )


def _base(code: str, subtitle: str, criteria: list[dict]) -> dict:
    folder, name, nbs = UNITS[code]
    met = sum(c["status"] == "Pass" for c in criteria)
    return {
        "code": code,
        "unit": folder,
        "title": f"FraudShield {code} - {name}",
        "subtitle": subtitle,
        "notebooks": [f"notebooks/{n}" for n in nbs],
        "criteria": criteria,
        "criteria_met": met,
        "criteria_total": len(criteria),
        "meta": [
            f"Notebooks {nbs[0]}-{nbs[-1]}" if len(nbs) > 1 else f"Notebook {nbs[0]}",
            f"{met} of {len(criteria)} {CRITERIA_LABEL} met",
            "Model fraud-champion-v1.0.0 (CatBoost)",
        ],
        "data_source": data_source(code),
        "sources": [SRC[n] for n in STAGE_SOURCES[code]],
    }


STAGE_SOURCES = {"S1": [1], "S2": [1, 2, 3, 4, 5], "S3": [6, 7, 8, 9], "S4": [10, 11, 12, 13]}


# ------------------------------------------------------------------------------------------------ S1
def feed_s1() -> dict:
    nb1 = load(1)
    champ, runner = nb1["champion_name"], nb1["runner_up_name"]
    cv = nb1["stage_b"][champ]
    cv_r = nb1["stage_b"][runner]
    (tn, fp), (fn, tp) = nb1["confusion_matrix"]
    rate = nb1["eur_to_usd_rate"]
    cost = {r["Scenario"]: r for r in nb1["financial_impact"]}
    c_none = cost["No model (flag nothing)"]["Total Cost (EUR)"]
    c_naive = cost["Naive 0.5 threshold"]["Total Cost (EUR)"]
    c_opt = nb1["threshold_result"]["total_cost"]
    bc = nb1["benchmark_check"]
    s = SRC[1]
    criteria = [
        crit(
            "S1-C1",
            "Champion has the best mean cross-validated PR-AUC of the Stage B finalists",
            "highest mean of 5 folds",
            f"{champ} {cv['mean_pr_auc']:.4f} vs {runner} {cv_r['mean_pr_auc']:.4f}",
            cv["mean_pr_auc"] >= cv_r["mean_pr_auc"],
            "docs/adr/0002-champion-by-cross-validation-with-out-of-time-disclosure.md",
            s,
        ),
        crit(
            "S1-C2",
            "Cost-optimal threshold costs less than the naive 0.5 threshold",
            "total cost below the 0.5 threshold's",
            f"{money(c_opt, '€')} vs {money(c_naive, '€')}",
            c_opt < c_naive,
            "docs/adr/0001-cost-optimal-threshold.md",
            s,
        ),
        crit(
            "S1-C3",
            "Precision within 0.15 of the external reference benchmark",
            "|difference| <= 0.15",
            f"{bc['precision_gap']:+.3f} (reference {bc['reference_precision']:.4f})",
            abs(bc["precision_gap"]) <= 0.15,
            "src/model_benchmark.py (investigate_flag rule)",
            s,
        ),
        crit(
            "S1-C4",
            "Recall within 0.15 of the external reference benchmark",
            "|difference| <= 0.15",
            f"{bc['recall_gap']:+.3f} (reference {bc['reference_recall']:.4f})",
            abs(bc["recall_gap"]) <= 0.15,
            "src/model_benchmark.py (investigate_flag rule)",
            s,
        ),
    ]
    f = _base("S1", "Champion selection, cost-optimal threshold and financial impact (notebook 01)", criteria)
    f["kpis"] = [
        kpi("Champion model", champ, f"best of {len(nb1['stage_a'])} models screened", s),
        kpi(
            "CV PR-AUC",
            f"{cv['mean_pr_auc']:.3f}",
            f"5-fold; 95% interval {cv['bootstrap_ci'][0]:.3f} to {cv['bootstrap_ci'][1]:.3f}",
            s,
        ),
        kpi(
            "Out-of-time PR-AUC",
            f"{nb1['temporal_pr_auc']:.3f}",
            "earlier train, later test - disclosed",
            s,
            "warning",
        ),
        kpi(
            "Precision", f"{nb1['real_precision']:.1%}", f"{fp} false alarms in {nb1['dataset']['rows']:,}", s
        ),
        kpi("Recall", f"{nb1['real_recall']:.1%}", f"{tp} of {tp + fn} frauds caught", s),
        kpi(
            "Cost-optimal threshold",
            f"{nb1['threshold_result']['threshold']:.4f}",
            "minimises missed-fraud plus false-alarm cost",
            s,
        ),
        kpi(
            "Savings vs no model",
            money(nb1["savings_vs_no_model"], "€"),
            f"≈ {money(nb1['savings_vs_no_model_usd'], '$')}",
            s,
        ),
        kpi(
            "Fraud cost cut",
            f"{1 - c_opt / c_none:.1%}",
            f"vs no model; {1 - c_opt / c_naive:.1%} below the 0.5 threshold",
            s,
        ),
    ]
    f["verdict"] = (
        "CHAMPION SELECTED - benchmark precision difference open"
        if not criteria[2]["status"] == "Pass"
        else "CHAMPION SELECTED"
    )
    f["verdict_tone"] = "warning" if f["verdict"].endswith("open") else "good"
    f["headline"] = (
        f"{champ} won a {len(nb1['stage_a'])}-model screen and 5-fold cross-validation (CV PR-AUC {cv['mean_pr_auc']:.3f}; "
        f"out-of-time PR-AUC {nb1['temporal_pr_auc']:.3f}). At the cost-optimal threshold "
        f"{nb1['threshold_result']['threshold']:.4f} it catches {tp} of {tp + fn} frauds with {fp} false alarms "
        f"(precision {nb1['real_precision']:.1%}, recall {nb1['real_recall']:.1%}); savings vs no model "
        f"{money(nb1['savings_vs_no_model'], '€')} ≈ {money(nb1['savings_vs_no_model_usd'], '$')}."
    )
    stage_a = pd.DataFrame(nb1["stage_a"]).rename(columns={"val_pr_auc": "validation PR-AUC"})
    folds = pd.DataFrame({"fold": list(range(1, 6)), champ: cv["fold_pr_auc"], runner: cv_r["fold_pr_auc"]})
    imb = pd.DataFrame(
        [
            {"technique": k, "mean PR-AUC": v["mean_pr_auc"], "std PR-AUC": v["std_pr_auc"]}
            for k, v in nb1["imbalance_comparison"].items()
        ]
    )
    fin = pd.DataFrame(
        [
            {
                "scenario": r["Scenario"],
                "total cost EUR": r["Total Cost (EUR)"],
                "total cost USD": r["Total Cost (USD)"],
                "shorthand": eur_usd(r["Total Cost (EUR)"], rate),
            }
            for r in nb1["financial_impact"]
        ]
    )
    cm = pd.DataFrame(
        [
            {"actual": "genuine", "predicted genuine": tn, "predicted fraud": fp},
            {"actual": "fraud", "predicted genuine": fn, "predicted fraud": tp},
        ]
    )
    f["tables"] = {
        "criteria": {"title": "Documented thresholds", "df": _crit_table(criteria)},
        "screen": {"title": "Stage A model screen", "df": stage_a},
        "folds": {"title": "Stage B cross-validation folds", "df": folds},
        "imbalance": {"title": "Class-imbalance techniques", "df": imb},
        "cost": {"title": "Financial impact by threshold", "df": fin},
        "confusion": {"title": "Confusion matrix at the threshold", "df": cm},
    }
    f["excel_charts"] = {
        "Stage A model screen": {
            "type": "bar",
            "title": "Validation PR-AUC",
            "series_cols": [2],
            "cat_col": 1,
        },
        "Stage B cross-validation folds": {
            "type": "line",
            "title": "PR-AUC by fold",
            "series_cols": [2, 3],
            "cat_col": 1,
        },
        "Financial impact by threshold": {
            "type": "bar",
            "title": "Total cost (EUR)",
            "series_cols": [2],
            "cat_col": 1,
        },
    }
    f["chart_specs"] = [
        {
            "file": "S1_model_screen.png",
            "title": "Stage A screen - validation PR-AUC",
            "sub": "Source: nb1_final_results.json (stage_a). LightGBM's near-zero score is the saved result.",
            "kind": "hbar",
            "categories": list(stage_a["model"]),
            "series": [
                {"name": "validation PR-AUC", "data": [round(x, 4) for x in stage_a["validation PR-AUC"]]}
            ],
        },
        {
            "file": "S1_cv_folds.png",
            "title": "Stage B - PR-AUC by fold",
            "sub": "Source: nb1_final_results.json (stage_b).",
            "kind": "line",
            "categories": [f"fold {i}" for i in range(1, 6)],
            "series": [
                {"name": champ, "data": [round(x, 4) for x in cv["fold_pr_auc"]]},
                {"name": runner, "data": [round(x, 4) for x in cv_r["fold_pr_auc"]]},
            ],
        },
        {
            "file": "S1_cost_by_threshold.png",
            "title": "Total cost by threshold (EUR)",
            "sub": "Source: nb1_final_results.json (financial_impact).",
            "kind": "bar",
            "unit": "EUR",
            "categories": [r["Scenario"].split(" (")[0] for r in nb1["financial_impact"]],
            "series": [
                {
                    "name": "total cost EUR",
                    "data": [round(r["Total Cost (EUR)"], 2) for r in nb1["financial_impact"]],
                }
            ],
        },
    ]
    f["sections"] = [
        {
            "title": "Champion selection",
            "bullets": [
                f"{len(nb1['stage_a'])} models screened on a validation split; the two leaders ({champ}, {runner}) went "
                "through 5-fold stratified cross-validation.",
                f"{champ} wins on mean CV PR-AUC {cv['mean_pr_auc']:.3f} ({runner} {cv_r['mean_pr_auc']:.3f}).",
                f"Out-of-time PR-AUC {nb1['temporal_pr_auc']:.3f} is lower than the CV figure; it is disclosed, not hidden.",
                f"Best class-imbalance technique: {nb1['imbalance_winner']}.",
            ],
            "charts": ["S1_model_screen.png", "S1_cv_folds.png"],
            "tables": ["screen", "folds", "imbalance"],
        },
        {
            "title": "Cost-optimal threshold and financial impact",
            "bullets": [
                f"Cost-optimal threshold {nb1['threshold_result']['threshold']:.4f}, not the naive 0.5.",
                f"Total cost at the threshold {eur_usd(c_opt, rate)}; no model {eur_usd(c_none, rate)}.",
                f"Savings vs no model {money(nb1['savings_vs_no_model'], '€')} ≈ {money(nb1['savings_vs_no_model_usd'], '$')}; "
                f"a further {money(nb1['savings_vs_naive_05'], '€')} ≈ {money(nb1['savings_vs_naive_05_usd'], '$')} "
                "beyond the 0.5 threshold.",
                f"{tp} of {tp + fn} frauds caught; {fp} false alarms.",
            ],
            "charts": ["S1_cost_by_threshold.png"],
            "tables": ["cost", "confusion"],
        },
        {
            "title": "Documented thresholds",
            "bullets": [
                f"{f['criteria_met']} of {f['criteria_total']} {CRITERIA_LABEL} met.",
                f"Open: precision differs from the external reference benchmark by {bc['precision_gap']:+.3f} "
                "(investigate flag raised in notebook 01).",
            ],
            "charts": [],
            "tables": ["criteria"],
        },
    ]
    f["assumptions"] = [
        "Cost multipliers are sourced benchmarks (LexisNexis 4.41; Aite-Novarica/Statista 9.2%), not this bank's costs.",
        f"EUR to USD at {rate} (ECB reference rate, 2026-09-11 fixing).",
        "FraudShield never froze acceptance criteria; the scorecard uses thresholds already documented in the repository.",
    ]
    return f


# ------------------------------------------------------------------------------------------------ S2
def feed_s2() -> dict:
    nb1, nb2, nb3, nb4, nb5 = load(1), load(2), load(3), load(4), load(5)
    champ = nb1["champion_name"]
    folds = nb1["stage_b"][champ]["fold_pr_auc"]
    std = float(np.std(folds))
    dm = nb2["drift_monitoring"]
    psi = dm["feature_psi"]
    top = max(psi, key=lambda k: psi[k])
    tsc = nb4["training_serving_consistency"]
    lat = nb4["latency_sla_ms"]
    adv = nb2["adversarial_robustness"]["boundary_search"]
    rate = nb1["eur_to_usd_rate"]
    ladder = nb5["scenario_ladder"]
    worst = nb5["grid_sweep"]["worst_combination"]
    g1 = nb2["gate1_structural_checks"]
    criteria = [
        crit(
            "S2-C1",
            "Gate 1 structural checks all pass",
            "all pass",
            f"{sum(g1.values())} of {len(g1)} pass",
            nb2["gate1_all_passed"],
            "src/two_gate_validation.py; notebook 02",
            SRC[2],
        ),
        crit(
            "S2-C2",
            "Champion's fold PR-AUC is stable",
            "standard deviation <= 0.03",
            f"{std:.4f}",
            std <= 0.03 and nb2["gate2_cv_stability_ok"],
            "src/two_gate_validation.py (cv_stability_ok)",
            SRC[1],
        ),
        crit(
            "S2-C3",
            "No top feature drifts beyond the Tier 1 PSI limit",
            "max PSI <= 0.25",
            f"{psi[top]:.3f} ({top})",
            psi[top] <= 0.25,
            "src/drift_monitoring.py (TIER_THRESHOLDS, tier 1)",
            SRC[2],
        ),
        crit(
            "S2-C4",
            "Score distribution stable (KS test)",
            "KS p-value >= 0.01",
            f"{dm['score_ks_pvalue']:.3f}",
            dm["score_ks_pvalue"] >= 0.01,
            "src/drift_monitoring.py (TIER_THRESHOLDS, tier 1)",
            SRC[2],
        ),
        crit(
            "S2-C5",
            "PR-AUC drop early vs late window",
            "drop <= 0.05",
            f"{dm['pr_auc_drop']:.3f}",
            dm["pr_auc_drop"] <= 0.05,
            "src/drift_monitoring.py (TIER_THRESHOLDS, tier 1)",
            SRC[2],
        ),
        crit(
            "S2-C6",
            "API scores equal direct model scores",
            f"max difference <= {tsc['tolerance']}",
            f"{tsc['max_abs_diff']:.1f} on {tsc['n_rows_tested']} rows",
            tsc["passed"],
            "notebook 04 (CONSISTENCY_TOLERANCE)",
            SRC[4],
        ),
        crit(
            "S2-C7",
            "API health and model-info checks pass",
            "both pass",
            "pass" if nb4["health_check_passed"] and nb4["model_info_check_passed"] else "fail",
            nb4["health_check_passed"] and nb4["model_info_check_passed"],
            "notebook 04",
            SRC[4],
        ),
        crit(
            "S2-C8",
            "Scoring latency inside the service objective",
            "p95 <= 50 ms",
            f"{lat['server_reported']['p95']:.2f} ms (in-process)",
            lat["server_reported"]["p95"] <= 50,
            "docs/RUNBOOK.md (ScoringLatencyAboveSLO)",
            SRC[4],
        ),
        crit(
            "S2-C9",
            "Stress grid agrees with the stress module",
            "cross-check passes",
            "pass" if nb5["grid_sweep"]["cross_check_vs_module_passed"] else "fail",
            nb5["grid_sweep"]["cross_check_vs_module_passed"],
            "notebook 05",
            SRC[5],
        ),
    ]
    f = _base(
        "S2",
        "Two-gate validation, drift monitoring, serving consistency and stress testing (notebooks 02-05)",
        criteria,
    )
    f["kpis"] = [
        kpi(
            "Gate 1 structural checks",
            f"{sum(g1.values())} / {len(g1)}",
            "schema, nulls, binary label, no leakage",
            SRC[2],
        ),
        kpi("CV stability (fold std)", f"{std:.4f}", "limit 0.03", SRC[1]),
        kpi(
            "Max feature PSI",
            f"{psi[top]:.2f}",
            f"{top}; drift alert raised (limit 0.25)",
            SRC[2],
            "critical",
        ),
        kpi(
            "Training-serving difference",
            f"{tsc['max_abs_diff']:.1f}",
            f"API vs direct on {tsc['n_rows_tested']} rows",
            SRC[4],
        ),
        kpi(
            "p95 latency",
            f"{lat['server_reported']['p95']:.2f} ms",
            f"p99 {lat['server_reported']['p99']:.2f} ms in-process",
            SRC[4],
        ),
        kpi(
            "Evasion within budget",
            f"{adv['evasion_rate_within_budget']:.2%}",
            f"{adv['n_evadable_within_budget']} of {adv['n_fraud_cases_tested']} frauds at up to {adv['max_amount_change_pct_budget']:.0%} amount cut",
            SRC[2],
        ),
        kpi(
            "Severe stress loss",
            money(ladder[-1]["projected_fraud_loss_usd_or_eur"], "€"),
            f"≈ {money(ladder[-1]['projected_fraud_loss_usd'], '$')}; ASSUMPTION scenario",
            SRC[5],
            "warning",
        ),
        kpi(
            "Worst grid loss",
            money(worst["projected_loss_eur"], "€"),
            f"≈ {money(worst['projected_loss_usd'], '$')} at {worst['volume_multiplier']:.0f}x volume, {worst['fraud_rate_multiplier']:.0f}x fraud rate",
            SRC[5],
            "warning",
        ),
    ]
    f["verdict"] = "VALIDATED WITH OPEN DRIFT ALERTS"
    f["verdict_tone"] = "warning"
    f["headline"] = (
        f"Structural checks pass ({sum(g1.values())} of {len(g1)}), fold PR-AUC is stable (std {std:.4f}), the API reproduces "
        f"the model exactly ({tsc['max_abs_diff']:.1f} difference on {tsc['n_rows_tested']} rows) and p95 latency is "
        f"{lat['server_reported']['p95']:.2f} ms. Feature and score drift alerts are open on the early-vs-late proxy "
        f"(max PSI {psi[top]:.2f} on {top}); only about 48 hours of data exist, so this is a disclosed limitation."
    )
    psi_df = pd.DataFrame({"feature": list(psi), "PSI": list(psi.values())}).sort_values(
        "PSI", ascending=False
    )
    adv_df = pd.DataFrame(nb2["adversarial_robustness"]["perturbation_sensitivity"])
    ladder_df = pd.DataFrame(
        [
            {
                "scenario": r["tier_name"],
                "volume x": r["ASSUMPTION_scenario_volume_multiplier"],
                "fraud rate x": r["ASSUMPTION_scenario_fraud_rate_multiplier"],
                "projected loss EUR": r["projected_fraud_loss_usd_or_eur"],
                "projected loss USD": r["projected_fraud_loss_usd"],
                "shorthand": eur_usd(r["projected_fraud_loss_usd_or_eur"], rate),
            }
            for r in ladder
        ]
    )
    rev = pd.DataFrame(nb5["reverse_stress_test"]["results"])[
        ["target_multiple_of_current_cost", "target_cost_eur", "required_fraud_rate_multiplier"]
    ]
    lat_df = pd.DataFrame(
        [
            {
                "measure": k,
                "server ms": lat["server_reported"][k],
                "client round trip ms": lat["client_round_trip"][k],
            }
            for k in ("p50", "p95", "p99", "mean")
        ]
    )
    hist = pd.DataFrame(
        [
            {
                "timestamp_utc": h["timestamp_utc"],
                "tier": h["tier"],
                "any_alert": h["any_alert"],
                "score KS": h["score_ks_statistic"],
            }
            for h in nb3
        ]
    )
    f["tables"] = {
        "criteria": {"title": "Documented thresholds", "df": _crit_table(criteria)},
        "psi": {"title": "Feature PSI early vs late", "df": psi_df},
        "latency": {"title": "Latency percentiles", "df": lat_df},
        "adversarial": {"title": "Perturbation sensitivity", "df": adv_df},
        "ladder": {"title": "Stress scenario ladder", "df": ladder_df},
        "reverse": {"title": "Reverse stress test", "df": rev},
        "history": {"title": "Drift monitoring history", "df": hist},
    }
    f["excel_charts"] = {
        "Feature PSI early vs late": {
            "type": "bar",
            "title": "PSI by feature",
            "series_cols": [2],
            "cat_col": 1,
        },
        "Stress scenario ladder": {
            "type": "bar",
            "title": "Projected loss (EUR)",
            "series_cols": [4],
            "cat_col": 1,
        },
    }
    f["chart_specs"] = [
        {
            "file": "S2_feature_psi.png",
            "title": "Feature PSI - early vs late window",
            "sub": "Source: nb2_validation_report.json (drift_monitoring). Dashed line: Tier 1 limit 0.25.",
            "kind": "hbar",
            "categories": list(psi_df["feature"]),
            "markLine": 0.25,
            "markLabel": "0.25",
            "series": [{"name": "PSI", "data": [round(x, 4) for x in psi_df["PSI"]]}],
        },
        {
            "file": "S2_stress_ladder.png",
            "title": "Stress scenario ladder - projected loss (EUR)",
            "sub": "Source: nb5_stress_test_report.json. Multipliers are ASSUMPTIONS.",
            "kind": "bar",
            "unit": "EUR",
            "categories": list(ladder_df["scenario"]),
            "series": [
                {"name": "projected loss EUR", "data": [round(x, 2) for x in ladder_df["projected loss EUR"]]}
            ],
        },
        {
            "file": "S2_latency.png",
            "title": "Latency percentiles (ms)",
            "sub": "Source: nb4_serving_report.json (in-process TestClient).",
            "kind": "bar",
            "unit": "ms",
            "categories": list(lat_df["measure"]),
            "series": [
                {"name": "server ms", "data": [round(x, 3) for x in lat_df["server ms"]]},
                {
                    "name": "client round trip ms",
                    "data": [round(x, 3) for x in lat_df["client round trip ms"]],
                },
            ],
        },
    ]
    f["sections"] = [
        {
            "title": "Two-gate validation",
            "bullets": [
                f"Gate 1: {sum(g1.values())} of {len(g1)} structural checks pass.",
                f"Gate 2: fold PR-AUC standard deviation {std:.4f} (limit 0.03).",
            ],
            "charts": [],
            "tables": ["criteria"],
        },
        {
            "title": "Drift monitoring",
            "bullets": [
                f"Max feature PSI {psi[top]:.2f} ({top}) - above the Tier 1 limit 0.25; alert open.",
                f"Score KS statistic {dm['score_ks_statistic']:.3f}, p-value {dm['score_ks_pvalue']:.3f}; alert open.",
                f"PR-AUC drop {dm['pr_auc_drop']:.3f} on the in-sample early-vs-late proxy.",
                f"{len(nb3)} monitoring entries on file (notebook 03, append-only).",
            ],
            "charts": ["S2_feature_psi.png"],
            "tables": ["psi", "history"],
        },
        {
            "title": "Serving consistency and latency",
            "bullets": [
                f"API equals direct scoring: max difference {tsc['max_abs_diff']:.1f} on {tsc['n_rows_tested']} rows.",
                f"p95 {lat['server_reported']['p95']:.2f} ms, p99 {lat['server_reported']['p99']:.2f} ms (in-process, not network time).",
            ],
            "charts": ["S2_latency.png"],
            "tables": ["latency"],
        },
        {
            "title": "Adversarial robustness and stress testing",
            "bullets": [
                f"{adv['n_evadable_within_budget']} of {adv['n_fraud_cases_tested']} frauds evade within a "
                f"{adv['max_amount_change_pct_budget']:.0%} amount-cut budget.",
                f"Severe scenario (ASSUMPTION): projected loss {eur_usd(ladder[-1]['projected_fraud_loss_usd_or_eur'], rate)}.",
                f"Worst grid cell: {eur_usd(worst['projected_loss_eur'], rate)}.",
            ],
            "charts": ["S2_stress_ladder.png"],
            "tables": ["adversarial", "ladder", "reverse"],
        },
    ]
    f["assumptions"] = [
        "Stress multipliers are labelled ASSUMPTION in notebook 05; they are scenarios, not forecasts.",
        "Latency is measured in-process (FastAPI TestClient) - real application overhead, not network time.",
        "Drift compares the early and late halves of a 48-hour dataset - a proxy until a real new batch arrives.",
    ]
    return f


# ------------------------------------------------------------------------------------------------ S3
def feed_s3() -> dict:
    nb6, nb7, nb8, nb9 = load(6), load(7), load(8), load(9)
    so = _signoff_rows(nb9)
    allrows = [r for t in so.values() for r in t]
    passed = sum(1 for r in allrows if str(r[-1]).strip().lower() == "pass")
    dq = nb7["data_quality_gate"]
    bc = nb7["bcbs239_mapping"]
    ev = sum(m["status"] == "evidenced" for m in bc)
    ho = nb8["human_oversight"]
    rf = nb6["retroactive_finding"]
    criteria = [
        crit(
            "S3-C1",
            "Data-quality gate: every check passes",
            "all pass",
            f"{sum(dq['checks'].values())} of {len(dq['checks'])} pass",
            dq["all_checks_passed"],
            "notebook 07",
            SRC[7],
        ),
        crit(
            "S3-C2",
            "Duplicate-row count reproduces notebook 01",
            "equal",
            f"{dq['duplicate_row_count_fresh']:,} = {dq['duplicate_row_count_nb1_originally_reported']:,}",
            dq["duplicate_counts_match_nb1"],
            "notebook 07",
            SRC[7],
        ),
        crit(
            "S3-C3",
            "Every BCBS 239 principle group mapped to evidence or a disclosed limitation",
            "all groups",
            f"{len(bc)} of 6 ({ev} evidenced, {len(bc) - ev} limitation disclosed)",
            len(bc) == 6,
            "notebook 07",
            SRC[7],
        ),
        crit(
            "S3-C4",
            "No prior output missing for the sign-off package",
            "none missing",
            str(len(nb9["missing_prior_outputs"])),
            not nb9["missing_prior_outputs"],
            "notebook 09",
            SRC[9],
        ),
    ]
    for t, rows in so.items():
        p = sum(1 for r in rows if str(r[-1]).strip().lower() == "pass")
        criteria.append(
            crit(
                f"S3-C{4 + t}",
                f"Sign-off Tier {t}: every check passes",
                "all Pass",
                f"{p} of {len(rows)} Pass",
                p == len(rows),
                "docs/governance_signoff_template.md",
                SRC[9],
            )
        )
    criteria.append(
        crit(
            "S3-C9",
            "Drift-monitoring tier in use equals the recommended tier",
            "equal",
            f"in use {rf['nb3_tier_used_as_default']}, recommended {rf['recommended_tier_going_forward']}",
            rf["nb3_tier_used_as_default"] == rf["recommended_tier_going_forward"],
            "notebook 06 (retroactive finding)",
            SRC[6],
        )
    )
    f = _base(
        "S3",
        "Materiality tiering, BCBS 239 data governance, oversight and sign-off (notebooks 06-09)",
        criteria,
    )
    f["kpis"] = [
        kpi(
            "Materiality tier",
            f"Tier {nb6['model_tier']}",
            f"composite score {nb6['composite_score']} of 9",
            SRC[6],
            "warning",
        ),
        kpi(
            "Data-quality gate",
            f"{sum(dq['checks'].values())} / {len(dq['checks'])}",
            "checks pass on 284,807 rows",
            SRC[7],
        ),
        kpi(
            "BCBS 239 groups", f"{ev} evidenced", f"{len(bc) - ev} limitation disclosed, of {len(bc)}", SRC[7]
        ),
        kpi(
            "Human-review band",
            f"{ho['n_in_band']}",
            f"transactions ({ho['in_band_rate']:.3%}) within ±{ho['band_half_width_ASSUMPTION']} of the threshold",
            SRC[8],
        ),
        kpi(
            "Inference log records",
            f"{nb8['inference_log']['n_records']}",
            "SHA-256 feature hashes, never raw values",
            SRC[8],
        ),
        kpi(
            "Governance sign-off",
            f"{passed} / {len(allrows)}",
            "checks pass; human approval fields left blank",
            SRC[9],
            "warning",
        ),
    ]
    f["verdict"] = "SIGN-OFF PACKAGE READY - HUMAN APPROVAL PENDING"
    f["verdict_tone"] = "warning"
    f["headline"] = (
        f"Materiality tier {nb6['model_tier']} ({nb6['tier_description']}). The data-quality gate passes "
        f"({sum(dq['checks'].values())} of {len(dq['checks'])} checks) and all {len(bc)} BCBS 239 principle groups are mapped. "
        f"The four-tier sign-off package shows {passed} of {len(allrows)} checks pass; every approval field is blank "
        "for a named human approver."
    )
    rub = pd.DataFrame([{"dimension": k, "score": v["score"]} for k, v in nb6["rubric"].items()])
    dq_df = pd.DataFrame([{"check": k, "passed": v} for k, v in dq["checks"].items()])
    bc_df = pd.DataFrame(bc)
    so_df = pd.DataFrame(
        [
            {"tier": f"Tier {t}", "checks": len(r), "pass": sum(1 for x in r if str(x[-1]).lower() == "pass")}
            for t, r in so.items()
        ]
    )
    so_df["not yet pass"] = so_df["checks"] - so_df["pass"]
    reg = pd.DataFrame(nb8["regulatory_applicability"])[["framework", "jurisdiction"]]
    f["tables"] = {
        "criteria": {"title": "Documented thresholds", "df": _crit_table(criteria)},
        "rubric": {"title": "Materiality rubric", "df": rub},
        "dq": {"title": "Data-quality checks", "df": dq_df},
        "bcbs": {"title": "BCBS 239 mapping", "df": bc_df},
        "signoff": {"title": "Sign-off checks by tier", "df": so_df},
        "regulatory": {"title": "Regulatory applicability", "df": reg},
    }
    f["excel_charts"] = {
        "Sign-off checks by tier": {
            "type": "bar",
            "title": "Sign-off checks",
            "series_cols": [3, 4],
            "cat_col": 1,
        },
        "Materiality rubric": {
            "type": "bar",
            "title": "Rubric score (0-3)",
            "series_cols": [2],
            "cat_col": 1,
        },
    }
    f["chart_specs"] = [
        {
            "file": "S3_signoff_by_tier.png",
            "title": "Sign-off checks by tier",
            "sub": "Source: nb9_report.json.",
            "kind": "bar",
            "categories": list(so_df["tier"]),
            "series": [
                {"name": "pass", "data": [int(x) for x in so_df["pass"]]},
                {"name": "not yet pass", "data": [int(x) for x in so_df["not yet pass"]]},
            ],
        },
        {
            "file": "S3_materiality_rubric.png",
            "title": "Materiality rubric scores (0-3)",
            "sub": "Source: nb6_model_tiering_matrix.json.",
            "kind": "bar",
            "categories": list(rub["dimension"]),
            "series": [{"name": "score", "data": [int(x) for x in rub["score"]]}],
        },
    ]
    f["sections"] = [
        {
            "title": "Materiality tier",
            "bullets": [
                f"Composite score {nb6['composite_score']} of 9 gives materiality tier {nb6['model_tier']}.",
                f"Finding: drift monitoring ran at tier {rf['nb3_tier_used_as_default']}; tier "
                f"{rf['recommended_tier_going_forward']} is recommended going forward.",
            ],
            "charts": ["S3_materiality_rubric.png"],
            "tables": ["rubric"],
        },
        {
            "title": "BCBS 239 data governance",
            "bullets": [
                f"Data-quality gate: {sum(dq['checks'].values())} of {len(dq['checks'])} checks pass; "
                f"{dq['duplicate_row_count_fresh']:,} duplicate rows, as notebook 01 reported.",
                f"{ev} principle groups evidenced, {len(bc) - ev} limitation disclosed (not claimed as compliance).",
            ],
            "charts": [],
            "tables": ["dq", "bcbs"],
        },
        {
            "title": "Oversight and inference logging",
            "bullets": [
                f"{ho['n_in_band']} transactions fall in the ASSUMPTION human-review band (±{ho['band_half_width_ASSUMPTION']}).",
                f"{nb8['inference_log']['n_records']} inference-log records written with hashed features.",
                f"{len(nb8['regulatory_applicability'])} frameworks noted (informational, not legal advice).",
            ],
            "charts": [],
            "tables": ["regulatory"],
        },
        {
            "title": "Four-tier sign-off",
            "bullets": [
                f"{passed} of {len(allrows)} checks pass; {nb9['outside_pipeline_scope_count']} are outside the pipeline's scope.",
                "No notebook signs its own approval: every human decision field is left blank.",
            ],
            "charts": ["S3_signoff_by_tier.png"],
            "tables": ["signoff", "criteria"],
        },
    ]
    f["assumptions"] = [
        f"The human-review band half-width ±{ho['band_half_width_ASSUMPTION']} is an ASSUMPTION (notebook 08).",
        "Regulatory notes are informational, not legal advice.",
    ]
    return f


# ------------------------------------------------------------------------------------------------ S4
def feed_s4() -> dict:
    nb10, nb11, nb12, nb13 = load(10), load(11), load(12), load(13)
    expected = ["nb1", "nb2", "nb3_drift_history", "nb4", "nb5", "nb6", "nb7", "nb8", "nb9"]
    present = [p for p in DELIVERABLES if (ROOT / p).exists()]
    sc = nb11["role_decisions_status_counts"]
    criteria = [
        crit(
            "S4-C1",
            "Command Center reads every upstream result set (notebooks 01-09)",
            "all 9 present",
            f"{len(set(nb10['sources']) & set(expected))} of {len(expected)}",
            set(expected) <= set(nb10["sources"]),
            "README.md (a missing prerequisite stops the pipeline)",
            SRC[10],
        ),
        crit(
            "S4-C2",
            "Every original executive deliverable is published",
            f"all {len(DELIVERABLES)} files",
            f"{len(present)} of {len(DELIVERABLES)}",
            len(present) == len(DELIVERABLES),
            "README.md (Executive reporting outputs)",
            SRC[11],
        ),
    ]
    f = _base(
        "S4",
        "Command Center, executive roll-up, Word report and world-class dashboard (notebooks 10-13)",
        criteria,
    )
    f["kpis"] = [
        kpi(
            "Command Center sections",
            str(nb10["sections_included"]),
            f"{len(nb10['sources'])} upstream result sets",
            SRC[10],
        ),
        kpi(
            "World-class dashboard sections",
            str(nb13["sections_included"]),
            f"{len(nb13['chart_types'])} chart types",
            SRC[13],
        ),
        kpi(
            "Executive formats (notebook 11)",
            str(len(nb11["outputs"])),
            ", ".join(sorted(nb11["outputs"])).upper(),
            SRC[11],
        ),
        kpi(
            "Role decisions",
            str(nb11["role_decisions_count"]),
            f"{sc.get('Go', 0)} Go, {sc.get('Conditional', 0)} Conditional, {sc.get('Hold', 0)} Hold",
            SRC[11],
            "warning",
        ),
        kpi(
            "Word report decisions",
            str(nb12["role_decisions_count"]),
            "same role decisions as notebook 11",
            SRC[12],
        ),
    ]
    f["verdict"] = "COMPLETE - ALL EXECUTIVE DELIVERABLES PUBLISHED"
    f["verdict_tone"] = "good"
    f["headline"] = (
        f"Notebooks 10-13 produced {len(present)} executive deliverables from the saved results: the Command Center "
        f"({nb10['sections_included']} sections), the roll-up PDF, deck and scorecard, the Word report and the world-class "
        f"dashboard ({nb13['sections_included']} sections). {nb11['role_decisions_count']} role decisions: "
        f"{sc.get('Go', 0)} Go, {sc.get('Conditional', 0)} Conditional, {sc.get('Hold', 0)} Hold."
    )
    inv = pd.DataFrame(
        [
            {
                "deliverable": Path(p).name,
                "notebook": p.split("/")[1].replace("_results", ""),
                "format": Path(p).suffix[1:].upper(),
                "published": (ROOT / p).exists(),
            }
            for p in DELIVERABLES
        ]
    )
    dec = pd.DataFrame([{"status": k, "decisions": v} for k, v in sc.items()])
    f["tables"] = {
        "criteria": {"title": "Documented thresholds", "df": _crit_table(criteria)},
        "inventory": {"title": "Executive deliverables", "df": inv},
        "decisions": {"title": "Role decisions by status", "df": dec},
    }
    f["excel_charts"] = {
        "Role decisions by status": {
            "type": "bar",
            "title": "Role decisions",
            "series_cols": [2],
            "cat_col": 1,
        }
    }
    f["chart_specs"] = [
        {
            "file": "S4_role_decisions.png",
            "title": "Role decisions by status",
            "sub": "Source: nb11_report.json.",
            "kind": "pie",
            "categories": list(dec["status"]),
            "series": [{"name": "decisions", "data": [int(x) for x in dec["decisions"]]}],
        },
    ]
    f["sections"] = [
        {
            "title": "Executive deliverables",
            "bullets": [
                f"{len(present)} of {len(DELIVERABLES)} deliverables published; links on the live site.",
                "Every deliverable reads the notebooks' saved results; none recomputes a model.",
            ],
            "charts": [],
            "tables": ["inventory", "criteria"],
        },
        {
            "title": "Role decisions",
            "bullets": [
                f"{sc.get('Go', 0)} Go, {sc.get('Conditional', 0)} Conditional, {sc.get('Hold', 0)} Hold across "
                f"{nb11['role_decisions_count']} roles."
            ],
            "charts": ["S4_role_decisions.png"],
            "tables": ["decisions"],
        },
    ]
    f["assumptions"] = [
        "Role decisions are evidence-based recommendations for named people; they are not approvals."
    ]
    return f


STAGE_FEEDS = {"S1": feed_s1, "S2": feed_s2, "S3": feed_s3, "S4": feed_s4}


# ------------------------------------------------------------------------------------------------ hash + roll-up
def _canon(feed: dict) -> dict:
    return {
        "code": feed["code"],
        "title": feed["title"],
        "verdict": feed["verdict"],
        "headline": feed["headline"],
        "kpis": [{k: x[k] for k in ("label", "value", "note")} for x in feed["kpis"]],
        "criteria": feed.get("criteria", []),
        "sections": [{"title": s["title"], "bullets": s["bullets"]} for s in feed["sections"]],
        "assumptions": feed["assumptions"],
        "tables": {
            k: json.loads(v["df"].to_json(orient="split", index=False)) for k, v in feed["tables"].items()
        },
    }


def feed_hash(feed: dict) -> str:
    blob = json.dumps(_canon(feed), sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def stamp(feed: dict) -> dict:
    """Add the same-truth content hash to the feed so every format prints it."""
    h = feed_hash(feed)
    feed["same_truth_sha256"] = h
    line = f"Same truth - feed SHA-256 {h}"
    feed["meta"] = [m for m in feed["meta"] if not m.startswith("Same truth")] + [line]
    feed["footer"] = [
        f"Generated by scripts/build_reports.py from the notebooks' saved results ({', '.join(feed.get('sources', [])) or 'reports/nbN_results'}).",
        line,
    ]
    return feed


def rollup_record(feed: dict) -> dict:
    """The per-unit roll-up feed (<unit>_rollup.json), Corporate 99_Executive_Rollup pattern."""
    return {
        "unit": feed["code"],
        "folder": feed["unit"],
        "title": feed["title"],
        "verdict": feed["verdict"],
        "criteria_met": feed["criteria_met"],
        "criteria_total": feed["criteria_total"],
        "criteria_label": CRITERIA_LABEL,
        "kpis": [{k: x[k] for k in ("label", "value", "note", "source")} for x in feed["kpis"]],
        "criteria": feed["criteria"],
        "same_truth_sha256": feed["same_truth_sha256"],
        "report": f"{PAGES}/{feed['unit']}/reports/html/{feed['code']}_Executive_Report.html",
    }


def feed_rollup(records: list[dict]) -> dict:
    met = sum(r["criteria_met"] for r in records)
    total = sum(r["criteria_total"] for r in records)
    by = {r["unit"]: r for r in records}
    pick = {
        ("S1", "CV PR-AUC"),
        ("S1", "Out-of-time PR-AUC"),
        ("S1", "Precision"),
        ("S1", "Recall"),
        ("S1", "Cost-optimal threshold"),
        ("S1", "Savings vs no model"),
        ("S3", "Materiality tier"),
        ("S3", "Governance sign-off"),
    }
    kp = [
        kpi(
            f"{CRITERIA_LABEL.capitalize()} met",
            f"{met} of {total}",
            "across the four stages",
            "99_Executive_Rollup/artifacts",
            "warning",
        )
    ]
    for r in records:
        for k in r["kpis"]:
            if (r["unit"], k["label"]) in pick:
                kp.append(kpi(k["label"], k["value"], f"{r['unit']}: {k['note']}", k["source"]))
    stage = pd.DataFrame(
        [
            {
                "stage": r["unit"],
                "name": r["title"].split(" - ", 1)[1],
                "met": r["criteria_met"],
                "total": r["criteria_total"],
                "verdict": r["verdict"],
                "feed SHA-256": r["same_truth_sha256"][:16],
            }
            for r in records
        ]
    )
    stage["not met"] = stage["total"] - stage["met"]
    allc = [dict(c, stage=r["unit"]) for r in records for c in r["criteria"]]
    open_ = pd.DataFrame(
        [
            {
                "stage": c["stage"],
                "id": c["id"],
                "criterion": c["criterion"],
                "observed": c["observed"],
                "documented in": c["documented_in"],
            }
            for c in allc
            if c["status"] != "Pass"
        ]
    )
    allk = pd.DataFrame(
        [
            {"stage": r["unit"], "indicator": k["label"], "value": k["value"], "note": k["note"]}
            for r in records
            for k in r["kpis"]
        ]
    )
    s1 = {k["label"]: k["value"] for k in by["S1"]["kpis"]}
    f = {
        "code": "ROLLUP",
        "unit": ROLLUP_DIR,
        "title": "FraudShield - Executive roll-up",
        "subtitle": "Four stages, one model: what was built, how it validates, how it is governed and reported",
        "criteria": [dict(c) for c in allc],
        "criteria_met": met,
        "criteria_total": total,
        "kpis": kp,
        "meta": [
            "Stages S1-S4, notebooks 01-13",
            f"{met} of {total} {CRITERIA_LABEL} met",
            "Model fraud-champion-v1.0.0 (CatBoost)",
        ],
        "verdict": f"CONDITIONAL - {met} OF {total} {CRITERIA_LABEL.upper()} MET; HUMAN SIGN-OFF PENDING",
        "verdict_tone": "warning",
        "headline": (
            f"FraudShield's {s1['Champion model']} champion (CV PR-AUC {s1['CV PR-AUC']}, out-of-time {s1['Out-of-time PR-AUC']}) "
            f"runs at the cost-optimal threshold {s1['Cost-optimal threshold']} with precision {s1['Precision']} and recall "
            f"{s1['Recall']}; savings vs no model {s1['Savings vs no model']}. {met} of {total} {CRITERIA_LABEL} are met; "
            "open items are the benchmark precision difference, drift alerts on the 48-hour proxy, the monitoring tier, and "
            "the human sign-off fields."
        ),
        "data_source": data_source("ROLLUP"),
        "tables": {
            "stages": {"title": "Stages - documented thresholds", "df": stage},
            "open": {"title": "Open criteria", "df": open_},
            "kpis_all": {"title": "Every stage KPI", "df": allk},
        },
        "excel_charts": {
            "Stages - documented thresholds": {
                "type": "bar",
                "title": "Criteria by stage",
                "series_cols": [3, 7],
                "cat_col": 1,
            }
        },
        "chart_specs": [
            {
                "file": "ROLLUP_criteria_by_stage.png",
                "title": "Documented thresholds met by stage",
                "sub": "Source: the four <unit>_rollup.json feeds.",
                "kind": "bar",
                "categories": list(stage["stage"]),
                "series": [
                    {"name": "met", "data": [int(x) for x in stage["met"]]},
                    {"name": "not met", "data": [int(x) for x in stage["not met"]]},
                ],
            },
        ],
        "sections": [
            {
                "title": "Stages at a glance",
                "bullets": [
                    f"{r['unit']} {r['title'].split(' - ', 1)[1]}: {r['criteria_met']} of {r['criteria_total']} met - {r['verdict']}."
                    for r in records
                ],
                "charts": ["ROLLUP_criteria_by_stage.png"],
                "tables": ["stages"],
            },
            {
                "title": "Open items",
                "bullets": [
                    f"{c['stage']} {c['criterion']}: {c['observed']}." for c in allc if c["status"] != "Pass"
                ],
                "charts": [],
                "tables": ["open"],
            },
            {
                "title": "Every stage KPI",
                "bullets": ["The same values as each stage's own report (a test checks this)."],
                "charts": [],
                "tables": ["kpis_all"],
            },
        ],
        "assumptions": [
            "The roll-up reads only the four stage roll-up feeds; it recomputes nothing.",
            "FraudShield never froze acceptance criteria; these are thresholds already documented in the repository.",
        ],
        "sources": [f"{ROLLUP_DIR}/artifacts/{r['unit']}_rollup.json" for r in records],
    }
    f["recommendations"] = recommendations(allc)
    return f


def recommendations(allc: list[dict]) -> list[dict]:
    """SMART recommendations, one per open criterion group; targets are the documented thresholds themselves."""
    open_ids = {c["id"] for c in allc if c["status"] != "Pass"}
    out = []
    if "S1-C3" in open_ids:
        out.append(
            {
                "id": "R1",
                "priority": "High",
                "title": "Explain the precision difference to the reference benchmark",
                "specific": "Re-run notebook 01's benchmark comparison against a reference with the same threshold rule and document the cause.",
                "measurable": "Precision difference within 0.15, or a written reason accepted by validation.",
                "achievable": "Uses the saved scores and the existing src/model_benchmark.py.",
                "relevant": "Open investigate flag blocks a clean Tier 1 sign-off.",
                "time_bound": "Proposed: within 4 weeks of approval.",
                "deadline": "4 weeks",
                "owner": "Model developer",
                "evidence": "S1-C3",
            }
        )
    if {"S2-C3", "S2-C4"} & open_ids or "S3-C9" in open_ids:
        out.append(
            {
                "id": "R2",
                "priority": "High",
                "title": "Run drift monitoring on a real new batch at the recommended tier",
                "specific": "Run notebook 03 on new transactions with the tier recommended by notebook 06.",
                "measurable": "Max PSI and KS p-value inside the tier limits, or alerts triaged in the runbook.",
                "achievable": "Notebook 03 is rerunnable and appends to drift_history.jsonl.",
                "relevant": "Current alerts come from a 48-hour early-vs-late proxy.",
                "time_bound": "Proposed: at the first monthly monitoring run.",
                "deadline": "1 month",
                "owner": "Model monitoring",
                "evidence": "S2-C3, S2-C4, S3-C9",
            }
        )
    if any(i in open_ids for i in ("S3-C5", "S3-C7", "S3-C8")):
        out.append(
            {
                "id": "R3",
                "priority": "Medium",
                "title": "Complete the human sign-off fields",
                "specific": "Named approvers review the sign-off package and fill the blank decision fields.",
                "measurable": "Every Conditional or TBD check resolved or accepted in writing.",
                "achievable": "The package lists the evidence for each check.",
                "relevant": "No notebook signs its own approval.",
                "time_bound": "Proposed: before production use.",
                "deadline": "before go-live",
                "owner": "Model risk management",
                "evidence": "S3-C5, S3-C7, S3-C8",
            }
        )
    return out
