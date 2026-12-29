"""Register the FraudShield champion model in an MLflow model registry, from the notebooks' saved results.

Reads only what the notebooks already produced (reports/nb*_results/*.json and the champion model file), so it
re-estimates nothing. It records one MLflow run with the headline metrics, the cost-optimal threshold, the
governance facts as tags and the model file as an artifact, then creates a registry version with the alias
"champion" only when every governance sign-off check passed, otherwise "conditional".

    pip install mlflow
    python mlops/register_model.py                              # local registry: mlops/mlflow.db
    mlflow ui --backend-store-uri sqlite:///mlops/mlflow.db      # browse at http://127.0.0.1:5000

Set MLFLOW_TRACKING_URI to use a shared tracking server instead (Databricks, Azure ML, SageMaker or self-hosted).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
MODEL_FILE = ROOT / "deployment" / "model" / "champion_model.pkl"
REGISTERED_NAME = "fraudshield-card-fraud"
os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")  # no usage data leaves the institution
os.environ.setdefault("DO_NOT_TRACK", "1")


def _load(rel: str) -> dict:
    p = REPORTS / rel
    if not p.exists():
        raise FileNotFoundError(f"{rel} missing - run the notebook that writes it first")
    return json.loads(p.read_text(encoding="utf-8"))


def signoff_counts(nb9: dict) -> tuple[int, int]:
    """Pass count and total over every tier of the notebook-09 governance sign-off package."""
    rows = [r for k, v in nb9.items() if k.startswith("tier") and k.endswith("_rows") for r in v]
    return sum(1 for r in rows if str(r[-1]).strip().lower() == "pass"), len(rows)


def summarise() -> dict:
    nb1 = _load("nb1_results/nb1_final_results.json")
    nb4 = _load("nb4_results/nb4_serving_report.json")
    nb6 = _load("nb6_results/nb6_model_tiering_matrix.json")
    nb9 = _load("nb9_results/nb9_report.json")
    champ = nb1["champion_name"]
    cv = nb1["stage_b"][champ]
    passed, total = signoff_counts(nb9)
    metrics = {
        "cv_pr_auc": cv["mean_pr_auc"],
        "cv_pr_auc_ci_low": cv["bootstrap_ci"][0],
        "cv_pr_auc_ci_high": cv["bootstrap_ci"][1],
        "temporal_pr_auc": nb1["temporal_pr_auc"],
        "precision": nb1["real_precision"],
        "recall": nb1["real_recall"],
        "threshold": nb1["threshold_result"]["threshold"],
        "total_cost_eur": nb1["threshold_result"]["total_cost"],
        "savings_vs_no_model_eur": nb1["savings_vs_no_model"],
        "savings_vs_no_model_usd": nb1["savings_vs_no_model_usd"],
        "serving_max_abs_diff": nb4["training_serving_consistency"]["max_abs_diff"],
        "latency_p99_ms_server": nb4["latency_sla_ms"]["server_reported"]["p99"],
        "model_tier": nb6["model_tier"],
        "signoff_checks_passed": passed,
        "signoff_checks_total": total,
    }
    validated = total > 0 and passed == total
    params = {
        "champion": champ,
        "runner_up": nb1["runner_up_name"],
        "imbalance_strategy": nb1["imbalance_winner"],
        "random_seed": nb1["run_metadata"]["random_seed"],
        "rows": nb1["dataset"]["rows"],
        "model_sha256": hashlib.sha256(MODEL_FILE.read_bytes()).hexdigest(),
    }
    tags = {
        "verdict": f"governance sign-off {passed} of {total} checks pass; human approval fields left blank",
        "validated": str(validated).lower(),
        "model_tier": f"Tier {nb6['model_tier']} - {nb6.get('tier_description', '')}"[:250],
        "governance": "SR 26-2 aligned (successor to SR 11-7); BCBS 239 data governance (notebook 07)",
        "data": "Kaggle mlg-ulb/creditcardfraud - public, anonymised (PCA) European card transactions",
    }
    return {
        "params": params,
        "metrics": {k: float(v) for k, v in metrics.items()},
        "tags": tags,
        "validated": validated,
    }


def register(tracking_uri: str, experiment: str = "fraudshield") -> dict:
    import mlflow
    from mlflow.tracking import MlflowClient

    s = summarise()
    mlflow.set_tracking_uri(tracking_uri)
    if mlflow.get_experiment_by_name(experiment) is None:
        mlflow.create_experiment(experiment, artifact_location=(ROOT / "mlops" / "mlruns").as_uri())
    mlflow.set_experiment(experiment)
    client = MlflowClient()
    with mlflow.start_run(run_name=f"{s['params']['champion']} champion") as run:
        mlflow.log_params(s["params"])
        mlflow.log_metrics(s["metrics"])
        mlflow.set_tags(s["tags"])
        mlflow.log_artifact(str(MODEL_FILE), artifact_path="model")
        card = REPORTS / "nb2_results" / "model_card.md"
        if card.exists():
            mlflow.log_artifact(str(card), artifact_path="governance")
        mlflow.log_dict(s, "governance/summary.json")
        source = f"{run.info.artifact_uri}/model"
    try:
        client.create_registered_model(REGISTERED_NAME, description="FraudShield card-fraud champion")
    except Exception:  # already registered on a previous run
        pass
    mv = client.create_model_version(REGISTERED_NAME, source=source, run_id=run.info.run_id, tags=s["tags"])
    alias = "champion" if s["validated"] else "conditional"
    client.set_registered_model_alias(REGISTERED_NAME, alias, mv.version)
    print(f"{REGISTERED_NAME} v{mv.version} @{alias} - {len(s['metrics'])} metrics; {s['tags']['verdict']}")
    return {"model": REGISTERED_NAME, "version": mv.version, "alias": alias}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    default = os.environ.get("MLFLOW_TRACKING_URI", f"sqlite:///{(ROOT / 'mlops' / 'mlflow.db').as_posix()}")
    ap.add_argument("--tracking-uri", default=default)
    register(ap.parse_args().tracking_uri)


if __name__ == "__main__":
    main()
