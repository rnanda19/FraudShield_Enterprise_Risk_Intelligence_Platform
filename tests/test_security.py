"""Security controls of the scoring API: model fingerprint check, named rotatable keys, rate limit, request ids,
security headers and JSON logs without feature values. All run against the real champion model."""

from __future__ import annotations

import json
import logging
import shutil

import pytest
from fastapi.testclient import TestClient

from conftest import MODEL, _clean_env, load_module

COLS = [f"V{i}" for i in range(1, 29)] + ["Amount"]
FEATS = {k: 0.0 for k in COLS}


def _app(monkeypatch, name, **env):
    _clean_env()
    monkeypatch.setenv("MODEL_PATH", str(env.pop("MODEL_PATH", MODEL)))
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    return load_module(name, "deployment/app.py")


def test_shipped_model_fingerprint_matches():
    import hashlib

    recorded = (MODEL.parent / "champion_model.pkl.sha256").read_text().split()[0]
    assert hashlib.sha256(MODEL.read_bytes()).hexdigest() == recorded


def test_tampered_model_is_refused(monkeypatch, tmp_path):
    bad = tmp_path / "champion_model.pkl"
    bad.write_bytes(MODEL.read_bytes() + b"tampered")
    shutil.copy(MODEL.parent / "champion_model.pkl.sha256", tmp_path / "champion_model.pkl.sha256")
    mod = _app(monkeypatch, "fs_tampered", MODEL_PATH=bad)
    with TestClient(mod.app) as c:
        h = c.get("/health").json()
        assert (
            h["status"] == "degraded"
            and "fingerprint mismatch" in h["model_load_error"]
            and "/" not in h["model_load_error"]
        )
        assert c.post("/score", json={"features": FEATS}).status_code == 503
        assert c.get("/ready").status_code == 503  # Kubernetes takes the pod out of the Service
        assert "fs_model_integrity_failures_total 1.0" in c.get("/metrics").text


def test_model_without_fingerprint_is_refused_unless_overridden(monkeypatch, tmp_path):
    copy = tmp_path / "model.pkl"
    copy.write_bytes(MODEL.read_bytes())
    mod = _app(monkeypatch, "fs_nofp", MODEL_PATH=copy)
    with TestClient(mod.app) as c:
        assert "no fingerprint" in c.get("/health").json()["model_load_error"]
    mod = _app(monkeypatch, "fs_nofp_dev", MODEL_PATH=copy, FRAUDSHIELD_ALLOW_UNVERIFIED_MODEL="1")
    with TestClient(mod.app) as c:
        assert c.get("/health").json()["status"] == "ok"


def test_named_keys_and_rotation(monkeypatch):
    # rotation: old and new key are both valid during the switch-over, each counted under its client name
    mod = _app(monkeypatch, "fs_keys", FRAUDSHIELD_API_KEYS="analyst-ui:old-key,analyst-ui-2027:new-key")
    with TestClient(mod.app) as c:
        for key in ("old-key", "new-key"):
            assert c.post("/score", json={"features": FEATS}, headers={"X-API-Key": key}).status_code == 200
        assert c.post("/score", json={"features": FEATS}, headers={"X-API-Key": "nope"}).status_code == 401
        assert c.get("/model_info").status_code == 401
        m = c.get("/metrics").text
    assert 'fs_client_requests_total{client="analyst-ui"} 1.0' in m
    assert 'fs_client_requests_total{client="analyst-ui-2027"} 1.0' in m
    assert "old-key" not in m and "new-key" not in m


def test_rate_limit_returns_429_with_retry_after(monkeypatch):
    mod = _app(
        monkeypatch,
        "fs_rl",
        FRAUDSHIELD_API_KEY="k",
        FRAUDSHIELD_RATE_LIMIT_RPS="1",
        FRAUDSHIELD_RATE_LIMIT_BURST="3",
    )
    with TestClient(mod.app) as c:
        codes = [c.get("/model_info", headers={"X-API-Key": "k"}).status_code for _ in range(5)]
        assert codes[:3] == [200, 200, 200] and codes[3] == 429
        r = c.get("/model_info", headers={"X-API-Key": "k"})
        assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1
        assert c.get("/health").status_code == 200  # probes are never rate limited
        assert c.get("/ready").status_code == 200
        assert 'fs_rate_limited_total{client="default"}' in c.get("/metrics").text


def test_request_id_and_security_headers(monkeypatch):
    mod = _app(monkeypatch, "fs_hdr", FRAUDSHIELD_API_KEY="k")
    with TestClient(mod.app) as c:
        r = c.post("/score", json={"features": FEATS}, headers={"X-API-Key": "k", "X-Request-ID": "case-42"})
        assert r.headers["X-Request-ID"] == "case-42" and r.json()["request_id"] == "case-42"
        assert r.headers["X-Content-Type-Options"] == "nosniff" and r.headers["Cache-Control"] == "no-store"
        assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]
        weird = c.get("/health", headers={"X-Request-ID": "<script>"})
        assert weird.headers["X-Request-ID"] != "<script>"  # unsafe ids are replaced, never echoed
        assert c.post("/score", json={"features": FEATS}).headers["X-Request-ID"]  # also on a 401


def test_logs_are_json_and_never_contain_features(monkeypatch, caplog):
    mod = _app(monkeypatch, "fs_logs", FRAUDSHIELD_API_KEY="k")
    lines = []

    class Grab(logging.Handler):
        def emit(self, record):
            lines.append(self.format(record))

    h = Grab()
    h.setFormatter(mod._JsonFormatter())
    mod.logger.addHandler(h)
    try:
        feats = dict(FEATS, Amount=987654.32)
        with TestClient(mod.app) as c:
            c.post("/score", json={"features": feats}, headers={"X-API-Key": "k", "X-Request-ID": "log-1"})
    finally:
        mod.logger.removeHandler(h)
    parsed = [json.loads(x) for x in lines]
    assert any(p.get("request_id") == "log-1" and p.get("decision") in ("FLAG", "PASS") for p in parsed)
    assert all("987654" not in x for x in lines)


@pytest.mark.parametrize("endpoint", [None, "http://127.0.0.1:4318"])
def test_tracing_only_when_configured(monkeypatch, endpoint):
    env = {"OTEL_EXPORTER_OTLP_ENDPOINT": endpoint} if endpoint else {}
    mod = _app(monkeypatch, f"fs_otel_{bool(endpoint)}", **env)
    assert mod.TRACING is bool(endpoint)
