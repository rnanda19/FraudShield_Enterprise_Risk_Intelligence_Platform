"""Code-correctness tests for the src/ modules on synthetic data (not project results)."""

import numpy as np
import pandas as pd
import pytest
from sklearn.ensemble import RandomForestClassifier


@pytest.fixture(scope="module")
def data():
    np.random.seed(0)
    n = 500
    X = pd.DataFrame(np.random.randn(n, 5), columns=[f"f{i}" for i in range(5)])
    y = pd.Series(np.random.binomial(1, 0.05, n))
    amounts = np.abs(np.random.randn(n) * 50)
    df_fake = X.copy()
    df_fake["Class"] = y
    df_fake["Time"] = np.random.randint(0, 172792, n)
    df_fake["Amount"] = amounts
    df_fake["pred"] = np.random.binomial(1, 0.05, n)
    return X, y, amounts, n, df_fake


def test_class_imbalance_utils(data):
    X, y, amounts, n, df_fake = data
    df_fake = df_fake.copy()
    import class_imbalance_utils as ciu

    cw = ciu.get_class_weight(y)
    assert isinstance(cw, dict) and len(cw) == 2
    scores = np.random.rand(n)
    bt = ciu.best_threshold_by_cost(y.values, scores, 4.41, 9.2, amounts)
    assert "threshold" in bt


def test_two_gate_validation(data):
    X, y, amounts, n, df_fake = data
    df_fake = df_fake.copy()
    import two_gate_validation as tgv

    df_fake = X.copy()
    df_fake["Class"] = y
    g1 = tgv.run_gate1_structural_checks(df_fake, list(X.columns), "Class")
    assert isinstance(g1.all_passed, bool)
    df_fake["Time"] = np.random.randint(0, 172792, n)
    df_fake["Amount"] = amounts
    df_fake["pred"] = np.random.binomial(1, 0.05, n)
    conc = tgv.concentration_report_by_amount_and_time(df_fake, "Amount", "Time", "Class", "pred")
    assert len(conc) > 0
    stress = tgv.stress_test_scenario(df_fake, "Amount", 2.0, 3.0, 0.0017)
    assert "projected_fraud_loss_usd_or_eur" in stress


def test_drift_monitoring(data):
    X, y, amounts, n, df_fake = data
    df_fake = df_fake.copy()
    import drift_monitoring as dm

    psi = dm.population_stability_index(np.random.randn(300), np.random.randn(300) + 0.1)
    assert isinstance(psi, float)
    report = dm.compute_drift_report(
        X.iloc[:250],
        X.iloc[250:],
        np.random.rand(250),
        np.random.rand(250),
        0.75,
        0.70,
        list(X.columns)[:3],
        tier=1,
    )
    assert isinstance(report.any_alert, bool)
    early, late = dm.early_vs_late_window_proxy(df_fake, "Time")
    assert len(early) + len(late) == n


def test_model_benchmark(data):
    X, y, amounts, n, df_fake = data
    df_fake = df_fake.copy()
    import model_benchmark as mb

    candidates = {
        "rf1": RandomForestClassifier(n_estimators=10, random_state=42),
        "rf2": RandomForestClassifier(n_estimators=20, random_state=42),
    }
    stage_a = mb.run_stage_a_screening(X, y, candidates)
    assert len(stage_a) == 2
    top2 = {
        "rf1": RandomForestClassifier(n_estimators=10, random_state=42),
        "rf2": RandomForestClassifier(n_estimators=20, random_state=42),
    }
    stage_b = mb.run_stage_b_cv(X, y, top2, n_splits=3, n_bootstrap=50)
    champ = mb.select_champion(stage_b)
    assert champ in top2
    temporal_auc = mb.temporal_split_validation(
        df_fake, "Time", list(X.columns), "Class", RandomForestClassifier(n_estimators=10, random_state=42)
    )
    assert isinstance(temporal_auc, float)
    cmp_ext = mb.compare_to_external_benchmark(0.90, 0.70)
    assert "investigate_flag" in cmp_ext


def test_model_card_generator(data):
    X, y, amounts, n, df_fake = data
    df_fake = df_fake.copy()
    import model_card_generator as mcg

    card = mcg.ModelCardData(
        model_name="fraud-champion",
        version="v1.0.0-smoketest",
        training_data_snapshot_id="synthetic",
        code_commit_hash="abc123",
        intended_use="test",
        out_of_scope_uses=["n/a"],
        training_data_provenance="synthetic smoke test data",
        known_limitations=["synthetic data only"],
        pr_auc_cv=0.75,
        pr_auc_cv_bootstrap_ci=(0.70, 0.80),
        pr_auc_temporal_split=0.72,
        precision_at_threshold=0.9,
        recall_at_threshold=0.7,
        operating_threshold=0.5,
        external_benchmark_comparison={"note": "synthetic"},
    )
    md = mcg.render_markdown(card)
    html = mcg.render_html(card)
    assert "fraud-champion" in md and "<table>" in html


def test_cost_optimal_threshold_matches_brute_force():
    """The vectorised O(n log n) search must find the same minimum total cost as checking every threshold."""
    import class_imbalance_utils as ciu

    rng = np.random.default_rng(1)
    y = rng.binomial(1, 0.1, 400)
    s = np.clip(rng.normal(0.3 + 0.4 * y, 0.2), 0, 1)
    amt = rng.gamma(2, 30, 400)
    best = ciu.best_threshold_by_cost(y, s, 4.41, 9.2, amt)
    costs = []
    for t in np.unique(s):
        flag = s >= t
        fn = (~flag) & (y == 1)
        fp = flag & (y == 0)
        costs.append(amt[fn].sum() * 4.41 + amt[fp].sum() * 9.2 / 100)
    assert best["total_cost"] <= min(costs) + 1e-6


def test_psi_is_zero_for_identical_samples():
    import drift_monitoring as dm

    a = np.random.default_rng(3).normal(size=2000)
    assert dm.population_stability_index(a, a.copy()) == pytest.approx(0.0, abs=1e-9)
    assert dm.population_stability_index(a, a + 2.0) > 0.25  # a large shift is flagged


def test_adversarial_perturbation_runs_on_real_model():
    """Perturbation test on the real champion: shifting Amount/Time of caught cases is measured, not assumed."""
    import pickle

    import adversarial_robustness as ar
    from conftest import MODEL

    with open(MODEL, "rb") as fh:
        model = pickle.load(fh)
    cols = [f"V{i}" for i in range(1, 29)] + ["Amount"]

    def score_fn(df):
        return model.predict_proba(df[cols].to_numpy(dtype=np.float32))[:, 1]

    rng = np.random.default_rng(5)
    X = pd.DataFrame(rng.normal(0, 4, size=(3000, 29)), columns=cols)
    X["Amount"] = np.abs(X["Amount"]) * 50
    X["Time"] = rng.integers(0, 172792, len(X)).astype(float)
    thr = 0.04430724903309097
    caught = X[score_fn(X) >= thr]
    assert len(caught) > 0, "the synthetic sample should contain cases the model flags"
    res = ar.perturbation_sensitivity_test(score_fn, caught.head(50), thr)
    assert len(res) == 8 + 5  # 8 amount shifts + 5 time shifts, as documented
