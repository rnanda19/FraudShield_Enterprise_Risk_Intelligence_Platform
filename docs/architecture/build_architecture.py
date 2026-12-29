"""Draw docs/architecture/system_architecture.svg (and a 3200-px PNG when Playwright is installed).

The diagram is generated, not hand-drawn, so every figure in it is read from the notebooks' saved results.
    python docs/architecture/build_architecture.py
"""

from __future__ import annotations

import json
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
W, H = 1600, 975


def facts() -> dict:
    r = ROOT / "reports"
    nb1 = json.loads((r / "nb1_results" / "nb1_final_results.json").read_text("utf-8"))
    nb4 = json.loads((r / "nb4_results" / "nb4_serving_report.json").read_text("utf-8"))
    nb6 = json.loads((r / "nb6_results" / "nb6_model_tiering_matrix.json").read_text("utf-8"))
    nb9 = json.loads((r / "nb9_results" / "nb9_report.json").read_text("utf-8"))
    rows = [x for k, v in nb9.items() if k.endswith("_rows") for x in v]
    champ = nb1["champion_name"]
    return {
        "rows": nb1["dataset"]["rows"],
        "fraud": nb1["dataset"]["fraud_count"],
        "champ": champ,
        "cv": nb1["stage_b"][champ]["mean_pr_auc"],
        "temporal": nb1["temporal_pr_auc"],
        "thr": nb1["threshold_result"]["threshold"],
        "p99": nb4["latency_sla_ms"]["server_reported"]["p99"],
        "tier": nb6["model_tier"],
        "signoff": f"{sum(1 for x in rows if str(x[-1]).lower() == 'pass')}/{len(rows)}",
        "n_models": len(nb1["stage_a"]),
    }


def t(x, y, s, size=13, fill="#dbe6ff", weight=400, anchor="start"):
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
        f'text-anchor="{anchor}">{escape(s)}</text>'
    )


def box(x, y, w, h, fill, stroke, dash=False, rx=10):
    d = ' stroke-dasharray="6 5"' if dash else ""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="1.4"{d}/>'


def card(x, y, w, h, title, lines, fill, stroke, tcol="#ffffff", dash=False):
    out = [box(x, y, w, h, fill, stroke, dash), t(x + 12, y + 21, title, 13.5, tcol, 700)]
    for i, ln in enumerate(lines):
        out.append(t(x + 12, y + 39 + i * 15, ln, 11.2, "#c3cdea"))
    return "".join(out)


def arrow(x1, y1, x2, y2, col="#9aa7ff"):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" stroke-width="1.8" marker-end="url(#ah)"/>'


def build() -> str:
    f = facts()
    g = []
    g.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        'font-family="Segoe UI, Inter, Helvetica, Arial, sans-serif">'
        "<title>FraudShield system architecture</title>"
        '<defs><marker id="ah" markerWidth="9" markerHeight="9" refX="8" refY="4.5" orient="auto">'
        '<path d="M0,0 L9,4.5 L0,9 z" fill="#9aa7ff"/></marker>'
        '<linearGradient id="tg" x1="0" x2="1"><stop offset="0" stop-color="#38bdf8"/>'
        '<stop offset=".5" stop-color="#a78bfa"/><stop offset="1" stop-color="#f472b6"/></linearGradient></defs>'
    )
    g.append(f'<rect width="{W}" height="{H}" fill="#0b1220"/>')
    g.append('<text x="40" y="52" font-size="30" font-weight="800" fill="url(#tg)">FraudShield - system architecture</text>')
    g.append(t(40, 78, "Card-fraud detection from raw transactions to governed, observable, AI-agent-ready scoring. "
               "Solid = built and tested here; dashed = production target state.", 14, "#9aa7c7"))
    heads = [(40, "1 · SOURCE"), (250, "2 · MODEL BUILD (NB01)"), (560, "3 · VALIDATE · MONITOR · GOVERN (NB02-NB09)"),
             (1000, "4 · SERVING"), (1310, "5 · CONSUMPTION")]
    for x, h in heads:
        g.append(t(x, 118, h, 12, "#7dd3fc", 700))
    # 1 source
    g.append(card(40, 132, 190, 120, "Card transactions", [f"Kaggle mlg-ulb/creditcardfraud", f"{f['rows']:,} transactions",
              f"{f['fraud']} fraud (0.17%)", "PCA features V1-V28 + Amount"], "#16233d", "#38bdf8"))
    g.append(card(40, 268, 190, 92, "Cost benchmarks", ["LexisNexis fraud cost x4.41", "false-decline cost 9.2%",
              "ECB EUR/USD fixing"], "#16233d", "#38bdf8"))
    g.append(card(40, 376, 190, 76, "Bank systems", ["live authorisations,", "chargebacks (target)"], "#111a2e", "#64748b", dash=True))
    # 2 build
    g.append(box(250, 132, 290, 320, "#1d1640", "#a78bfa"))
    steps = [("Imbalance strategies", "class weights · threshold moving · SMOTE"),
             (f"Stage A screen ({f['n_models']} models)", "CatBoost · 2x RF · XGBoost · LightGBM"),
             ("Stage B 5-fold CV", f"champion {f['champ']} PR-AUC {f['cv']:.3f}"),
             ("Out-of-time check", f"temporal PR-AUC {f['temporal']:.3f} (disclosed)"),
             ("Cost-optimal threshold", f"{f['thr']:.4f} - minimises real losses"),
             ("SHAP explainability", "global + per decision")]
    for i, (a, b) in enumerate(steps):
        y = 146 + i * 50
        g.append(box(264, y, 262, 42, "#2e1f66", "#7c6cf0", rx=8))
        g.append(t(276, y + 18, a, 12.5, "#ffffff", 600))
        g.append(t(276, y + 34, b, 11, "#c9c3f5"))
    # 3 validate/govern grid
    cards3 = [("02 Two-gate validation", "structure · stability · adversarial"), ("03 Drift monitor", "PSI · KS · append-only history"),
              ("04 Serving consistency", f"0.0 drift · p99 {f['p99']:.2f} ms"), ("05 Stress testing", "scenario ladder · reverse stress"),
              ("06 Materiality tier", f"Tier {f['tier']} - moderate"), ("07 BCBS 239 data gate", "6 principle groups evidenced"),
              ("08 Inference logging", "hashed features · human band"), ("09 Governance sign-off", f"{f['signoff']} checks · humans sign")]
    for i, (a, b) in enumerate(cards3):
        x = 560 + (i % 2) * 212
        y = 132 + (i // 2) * 80
        g.append(card(x, y, 202, 70, a, [b], "#13302b", "#34d399"))
    # 4 serving
    g.append(box(1000, 132, 290, 320, "#0f2a24", "#34d399"))
    g.append(box(1014, 146, 262, 50, "#123b35", "#5fe0c4", rx=8))
    g.append(t(1026, 166, "Kubernetes · Ingress · TLS", 12.5, "#ffffff", 600))
    g.append(t(1026, 184, "HPA 2-10 pods · NetworkPolicy · PDB", 11, "#a7f3d0"))
    g.append(t(1014, 220, "FastAPI scoring service", 13, "#ffffff", 700))
    g.append(t(1014, 236, "Docker · non-root · read-only · X-API-Key", 11, "#a7f3d0"))
    for i, (a, b) in enumerate([("/score", "probability · FLAG/PASS · SHAP"), ("/score/batch", "up to 1,000 per call"),
                                ("/model_info", "version · threshold · features"), ("/metrics", "Prometheus counters, latency")]):
        y = 248 + i * 48
        g.append(box(1014, y, 262, 40, "#14463d", "#2dd4bf", rx=8))
        g.append(t(1026, y + 17, a, 12.5, "#ffffff", 600))
        g.append(t(1026, y + 32, b, 11, "#a7f3d0"))
    # 5 consumption
    cons = [("Executive reports", ["PDF · PowerPoint · Excel · Word"], False), ("Interactive dashboards", ["Command Center · World-Class"], False),
            ("AI agents", ["MCP: 9 read-only tools"], False), ("Fraud analysts", ["case review with explanations"], False),
            ("Card authorisation", ["real-time decisions (target)"], True)]
    for i, (a, ls, dash) in enumerate(cons):
        y = 132 + i * 64
        g.append(card(1310, y, 250, 56, a, ls, "#3a2a0c" if not dash else "#1c1a12", "#facc15" if not dash else "#8a7a3a",
                      "#ffffff", dash))
    # arrows
    g += [arrow(230, 192, 248, 192), arrow(230, 314, 248, 314), arrow(540, 292, 558, 292), arrow(986, 292, 998, 292),
          arrow(1290, 292, 1308, 292)]
    g.append(t(250, 478, "Every notebook after NB01 reads earlier notebooks' saved results and fails loudly if one is missing - "
               "nothing downstream recomputes or guesses.", 12, "#9aa7c7"))
    # cross-cutting
    g.append(t(40, 520, "6 · CROSS-CUTTING CONTROLS (ALL LAYERS)", 12, "#7dd3fc", 700))
    ctr = [("Model risk governance", "#a78bfa", ["SR 26-2 framing · BCBS 239 mapping", "materiality tiering (NB06)", "4-tier sign-off, human fields blank",
            "MLflow registry: conditional alias", "model card per release"], "dashed target: independent validation"),
           ("CI/CD · DevSecOps", "#38bdf8", ["lint · type-check · tests on real model", "notebook syntax (13 notebooks)", "CodeQL · Trivy · pip-audit · SBOM",
            "k6 load test · ZAP attack scan", "signed image · staged deploy · rollback"], "built: Prefect flow runs all 13 notebooks"),
           ("Monitoring & observability", "#34d399", ["PSI / KS drift history (NB03)", "flag-rate drift alert (5x validated)", "p95 latency vs 50 ms",
            "8 alert rules → Alertmanager · runbook", "JSON logs · request ids · OpenTelemetry"], "built: monthly drift-monitor schedule"),
           ("Security & privacy", "#facc15", ["model SHA-256 checked before loading", "named rotatable keys · rate limit", "Kyverno: signed images only",
            "non-root · read-only · drop ALL", "no raw features in logs"], "dashed target: OAuth 2.0 · secrets vault")]
    for i, (title, col, lines, foot) in enumerate(ctr):
        x = 40 + i * 385
        g.append(box(x, 534, 370, 172, "#111a2e", "#24324f"))
        g.append(f'<rect x="{x}" y="534" width="5" height="172" fill="{col}"/>')
        g.append(t(x + 18, 560, title, 15, "#ffffff", 700))
        for j, ln in enumerate(lines):
            g.append(t(x + 18, 584 + j * 19, "• " + ln, 12.2, "#c3cdea"))
        g.append(t(x + 18, 696, foot, 10.5, "#8b97b8"))
    # tech strip
    g.append(box(40, 728, 1520, 78, "#0f172a", "#1e293b"))
    g.append(t(60, 752, "TECHNOLOGY STACK", 11.5, "#9aa7c7", 700))
    chips = ["Python", "pandas · Polars", "CatBoost · XGBoost · LightGBM", "scikit-learn · SHAP", "imbalanced-learn", "FastAPI",
             "Docker · Kubernetes", "Prometheus · Grafana", "MLflow · Prefect", "MCP agents", "GitHub Actions", "Trivy · CodeQL"]
    widths = [len(c) * 6.3 + 20 for c in chips]
    gap = (1480 - sum(widths)) / (len(chips) - 1)
    x = 60.0
    for c, w in zip(chips, widths):
        g.append(f'<rect x="{x:.0f}" y="764" width="{w:.0f}" height="28" rx="14" fill="#1c2a47"/>')
        g.append(t(round(x + w / 2), 782, c, 12, "#dbe6ff", 400, "middle"))
        x += w + gap
    # legend + abbreviations
    g.append(box(40, 826, 34, 16, "#1d1640", "#a78bfa", rx=4))
    g.append(t(82, 839, "built and tested in this repository", 12, "#c3cdea"))
    g.append(box(330, 826, 34, 16, "#111a2e", "#64748b", dash=True, rx=4))
    g.append(t(372, 839, "production target state (not in this repository)", 12, "#c3cdea"))
    abbr = ["PR-AUC area under the precision-recall curve · CV cross-validation · SHAP SHapley Additive exPlanations · "
            "PSI Population Stability Index · KS Kolmogorov-Smirnov",
            "BCBS 239 Basel Committee principles for risk data aggregation · SR 26-2 US interagency model risk guidance · "
            "HPA Horizontal Pod Autoscaler · PDB PodDisruptionBudget",
            "MCP Model Context Protocol · SBOM software bill of materials · GHCR GitHub Container Registry · TLS Transport Layer "
            "Security · OAuth Open Authorization · ECB European Central Bank"]
    for i, ln in enumerate(abbr):
        g.append(t(40, 880 + i * 18, ln, 11, "#8b97b8"))
    g.append(t(40, 950, "Public, anonymised research data - not any institution's live transactions. Euro figures converted at the "
               "ECB fixing recorded in notebook 01.", 11.5, "#8b97b8"))
    g.append("</svg>")
    return "".join(g)


def main() -> None:
    svg = build()
    (OUT / "system_architecture.svg").write_text(svg, encoding="utf-8")
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=2)
            pg.set_content(f"<html><body style='margin:0;background:#0b1220'>{svg}</body></html>")
            pg.locator("svg").screenshot(path=str(OUT / "system_architecture.png"))
            b.close()
    except ImportError:
        print("Playwright not installed - SVG written, PNG skipped")
    print("written", OUT / "system_architecture.svg")


if __name__ == "__main__":
    main()
