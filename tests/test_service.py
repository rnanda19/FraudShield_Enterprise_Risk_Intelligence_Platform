"""Scoring-service tests against the REAL champion CatBoost model (deployment/model/champion_model.pkl).

Checks: health, model info, training-serving consistency (API probability == direct model probability),
the cost-optimal decision rule, exact SHAP explanations, batch scoring, input validation, API-key protection and
Prometheus metrics. Inputs are synthetic feature vectors - no customer data."""

from __future__ import annotations

import pickle

import numpy as np
import pytest
from fastapi.testclient import TestClient

from conftest import MODEL, load_module

COLS = [f"V{i}" for i in range(1, 29)] + ["Amount"]


def _vec(rng, amount=50.0, shift=0.0):
    f = {c: float(rng.normal(shift, 1.0)) for c in COLS[:-1]}
    f["Amount"] = amount
    return f


@pytest.fixture(scope="module")
def model():
    with open(MODEL, "rb") as fh:
        return pickle.load(fh)


@pytest.fixture()
def svc(monkeypatch):
    monkeypatch.setenv("MODEL_PATH", str(MODEL))
    monkeypatch.delenv("FRAUDSHIELD_API_KEY", raising=False)
    return load_module("fs_app_open", "deployment/app.py")


@pytest.fixture()
def keyed(monkeypatch):
    monkeypatch.setenv("MODEL_PATH", str(MODEL))
    monkeypatch.setenv("FRAUDSHIELD_API_KEY", "test-key")
    return load_module("fs_app_keyed", "deployment/app.py")


def test_health_and_model_info(svc):
    with TestClient(svc.app) as c:
        h = c.get("/health").json()
        assert h["model_loaded"] is True and h["status"] == "ok" and h["auth_required"] is False
        info = c.get("/model_info").json()
        assert info["expected_feature_columns"] == COLS
        assert abs(info["decision_threshold"] - 0.04430724903309097) < 1e-12  # cost-optimal, not 0.5


def test_training_serving_consistency(svc, model):
    rng = np.random.default_rng(42)
    rows = [_vec(rng, amount=float(rng.gamma(2, 40)), shift=s) for s in (0.0, -2.0, 1.5) for _ in range(20)]
    with TestClient(svc.app) as c:
        resp = c.post("/score/batch", json={"transactions": [{"features": r} for r in rows]})
    assert resp.status_code == 200
    api = np.array([r["fraud_probability"] for r in resp.json()])
    direct = model.predict_proba(np.array([[r[k] for k in COLS] for r in rows], dtype=np.float32))[:, 1]
    assert np.max(np.abs(api - direct)) < 1e-9
    for r in resp.json():
        expected = "FLAG" if r["fraud_probability"] >= r["threshold_used"] else "PASS"
        assert r["decision"] == expected


def test_explanations_are_exact_shap(svc, model):
    rng = np.random.default_rng(7)
    row = _vec(rng, amount=1.0, shift=-3.0)
    with TestClient(svc.app) as c:
        body = c.post("/score", json={"features": row, "explain": True}).json()
    contrib = body["top_contributions"]
    assert len(contrib) == 5 and {x["feature"] for x in contrib} <= set(COLS)
    from catboost import Pool

    x = np.array([[row[k] for k in COLS]], dtype=np.float32)
    sv = model.get_feature_importance(Pool(x, feature_names=COLS), type="ShapValues")[0]
    # SHAP values plus the expected value add up to the model's log-odds (exactness of TreeSHAP)
    logit = np.log(body["fraud_probability"] / (1 - body["fraud_probability"]))
    assert abs(sv.sum() - logit) < 1e-4
    top = COLS[int(np.argmax(np.abs(sv[:-1])))]
    assert contrib[0]["feature"] == top


def test_input_validation(svc):
    with TestClient(svc.app) as c:
        assert c.post("/score", json={"features": {"V1": 0.0}}).status_code == 422
        bad = {k: 0.0 for k in COLS}
        bad["Amount"] = -5.0
        assert c.post("/score", json={"features": bad}).status_code == 422
        assert c.post("/score/batch", json={"transactions": []}).status_code == 422


def test_batch_limit(svc, monkeypatch):
    monkeypatch.setattr(svc, "MAX_BATCH", 2)
    one = {"features": {k: 0.0 for k in COLS}}
    with TestClient(svc.app) as c:
        assert c.post("/score/batch", json={"transactions": [one] * 3}).status_code == 413


def test_api_key_and_metrics(keyed):
    feats = {k: 0.0 for k in COLS}
    with TestClient(keyed.app) as c:
        assert c.get("/health").status_code == 200  # probes stay open
        assert c.post("/score", json={"features": feats}).status_code == 401
        assert c.post("/score", json={"features": feats}, headers={"X-API-Key": "wrong"}).status_code == 401
        ok = c.post("/score", json={"features": feats}, headers={"X-API-Key": "test-key"})
        assert ok.status_code == 200
        m = c.get("/metrics").text
    assert 'fs_requests_total{route="/score",service="fraudshield_scoring",status="200"}' in m
    assert 'route="unauthorised"' in m and "fs_decisions_total" in m


def test_model_missing_reports_degraded(monkeypatch, tmp_path):
    monkeypatch.setenv("MODEL_PATH", str(tmp_path / "missing.pkl"))
    monkeypatch.delenv("FRAUDSHIELD_API_KEY", raising=False)
    mod = load_module("fs_app_missing", "deployment/app.py")
    with TestClient(mod.app) as c:
        assert c.get("/health").json()["status"] == "degraded"
        assert c.post("/score", json={"features": {k: 0.0 for k in COLS}}).status_code == 503
