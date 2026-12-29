"""FraudShield scoring service: real-time card-fraud probability from the champion CatBoost model.

Design (each choice is real, none decorative):
  - The model loads once at startup and is reused for every request.
  - Every response carries model_version and threshold_used, so any decision can be traced to the exact model
    and operating point that made it (governance trail, notebooks 02 and 09).
  - The default threshold is the cost-optimal 0.0443 that notebook 01 chose by minimising real fraud losses plus
    false-alarm costs - not the naive 0.5.
  - Per-request explanations are exact SHAP values from CatBoost itself, in log-odds units (positive = towards fraud).
  - X-API-Key protects every scoring endpoint (constant-time comparison); /health and /metrics stay open for
    probes and Prometheus. With FRAUDSHIELD_API_KEY unset, the service runs open for local development and says so.
  - The service never logs raw feature values.

Run locally:
    MODEL_PATH=deployment/model/champion_model.pkl FRAUDSHIELD_API_KEY=change-me uvicorn app:app --app-dir deployment
"""

from __future__ import annotations

import hmac
import logging
import os
import pickle
import time
import uuid
from contextlib import asynccontextmanager
from typing import Any, Optional

import numpy as np
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, REGISTRY, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("fraudshield_api")

MODEL_PATH = os.environ.get("MODEL_PATH", "./model/champion_model.pkl")
MODEL_VERSION = os.environ.get("MODEL_VERSION", "fraudshield-catboost-v1.0.0")
# cost-optimal operating point from notebook 01 (reports/nb1_results/nb1_final_results.json: threshold_result)
DECISION_THRESHOLD = float(os.environ.get("DECISION_THRESHOLD", "0.04430724903309097"))
API_KEY = os.environ.get("FRAUDSHIELD_API_KEY", "")
MAX_BATCH = int(os.environ.get("FRAUDSHIELD_MAX_BATCH", "1000"))
EXPECTED_FEATURE_COLUMNS = [f"V{i}" for i in range(1, 29)] + ["Amount"]  # creditcard.csv minus Time and Class
OPEN_PATHS = {"/health", "/metrics"}
SERVICE = "fraudshield_scoring"


def _metric(cls, name, doc, labels, **kw):
    """Reuse a collector that is already registered (module reloads, test runs) instead of failing."""
    existing = REGISTRY._names_to_collectors.get(name)  # noqa: SLF001 - public API has no lookup
    return existing if existing is not None else cls(name, doc, labels, **kw)


REQUESTS = _metric(
    Counter, "fs_requests_total", "Requests by route and HTTP status", ["service", "route", "status"]
)
LATENCY = _metric(
    Histogram,
    "fs_request_seconds",
    "Request latency in seconds",
    ["service", "route"],
    buckets=(0.002, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5),
)
DECISIONS = _metric(Counter, "fs_decisions_total", "Scoring decisions", ["service", "decision"])

_model: Any = None
_model_load_error: Optional[str] = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global _model, _model_load_error
    try:
        with open(MODEL_PATH, "rb") as f:
            _model = pickle.load(
                f
            )  # nosec B301 - the repository's own champion model, baked read-only into the image
        _model_load_error = None
        logger.info("Model loaded from %s (version=%s)", MODEL_PATH, MODEL_VERSION)
    except Exception as exc:  # noqa: BLE001 - startup must report, not crash silently
        _model, _model_load_error = None, str(exc)
        logger.error("MODEL FAILED TO LOAD at startup: %s", exc)
    if not API_KEY:
        logger.warning("FRAUDSHIELD_API_KEY is not set - scoring endpoints are open (local development only)")
    yield


app = FastAPI(
    title="FraudShield Scoring API",
    version=MODEL_VERSION,
    description="Real-time card-fraud scoring with the cost-optimal threshold and exact SHAP explanations.",
    lifespan=lifespan,
)


@app.middleware("http")
async def require_api_key(request: Request, call_next):
    start = time.perf_counter()
    path = request.url.path
    if API_KEY and path not in OPEN_PATHS:
        supplied = request.headers.get("X-API-Key", "")
        if not hmac.compare_digest(supplied.encode(), API_KEY.encode()):
            REQUESTS.labels(SERVICE, "unauthorised", "401").inc()
            return JSONResponse({"detail": "missing or invalid X-API-Key"}, status_code=401)
    response = await call_next(request)
    route = getattr(request.scope.get("route"), "path", "unmatched")
    REQUESTS.labels(SERVICE, route, str(response.status_code)).inc()
    LATENCY.labels(SERVICE, route).observe(time.perf_counter() - start)
    return response


class TransactionRequest(BaseModel):
    features: dict[str, float] = Field(
        ..., description="V1..V28 and Amount, e.g. {'V1': -1.36, ..., 'V28': -0.02, 'Amount': 149.62}"
    )
    explain: bool = Field(False, description="return the top SHAP contributions for this decision")


class BatchRequest(BaseModel):
    transactions: list[TransactionRequest] = Field(..., min_length=1)


class Contribution(BaseModel):
    feature: str
    shap_value: float


class ScoreResponse(BaseModel):
    request_id: str
    fraud_probability: float
    decision: str  # FLAG or PASS
    threshold_used: float
    model_version: str
    latency_ms: float
    top_contributions: Optional[list[Contribution]] = None


def _matrix(items: list[TransactionRequest]) -> np.ndarray:
    for i, it in enumerate(items):
        missing = [c for c in EXPECTED_FEATURE_COLUMNS if c not in it.features]
        if missing:
            where = f"transaction {i}: " if len(items) > 1 else ""
            raise HTTPException(status_code=422, detail=f"{where}missing required features: {missing}")
        bad = [c for c in EXPECTED_FEATURE_COLUMNS if not np.isfinite(it.features[c])]
        if bad:
            raise HTTPException(status_code=422, detail=f"non-finite values for: {bad}")
        if it.features["Amount"] < 0:
            raise HTTPException(status_code=422, detail="Amount must be zero or positive")
    return np.array([[it.features[c] for c in EXPECTED_FEATURE_COLUMNS] for it in items], dtype=np.float32)


def _contributions(row: np.ndarray, k: int = 5) -> list[Contribution]:
    """Exact SHAP values from CatBoost (last column is the expected value and is dropped)."""
    try:
        from catboost import Pool

        sv = _model.get_feature_importance(
            Pool(row, feature_names=EXPECTED_FEATURE_COLUMNS), type="ShapValues"
        )
        vals = np.asarray(sv)[0, :-1]
    except Exception:  # noqa: BLE001 - a non-CatBoost model has no native SHAP; explanations are then omitted
        return []
    order = np.argsort(-np.abs(vals))[:k]
    return [
        Contribution(feature=EXPECTED_FEATURE_COLUMNS[j], shap_value=round(float(vals[j]), 6)) for j in order
    ]


def _score(items: list[TransactionRequest]) -> list[ScoreResponse]:
    if _model is None:
        raise HTTPException(status_code=503, detail=f"Model not loaded: {_model_load_error}")
    X = _matrix(items)
    start = time.perf_counter()
    try:
        proba = _model.predict_proba(X)[:, 1]
    except Exception as exc:  # noqa: BLE001
        logger.error("scoring failed: %s", exc)
        raise HTTPException(status_code=500, detail="Scoring failed") from exc
    latency_ms = round((time.perf_counter() - start) * 1000.0, 3)
    out = []
    for i, (it, p) in enumerate(zip(items, proba)):
        decision = "FLAG" if p >= DECISION_THRESHOLD else "PASS"
        DECISIONS.labels(SERVICE, decision).inc()
        out.append(
            ScoreResponse(
                request_id=str(uuid.uuid4()),
                fraud_probability=float(p),
                decision=decision,
                threshold_used=DECISION_THRESHOLD,
                model_version=MODEL_VERSION,
                latency_ms=latency_ms,
                top_contributions=_contributions(X[i : i + 1]) if it.explain else None,
            )
        )
    return out


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok" if _model is not None else "degraded",
        "model_loaded": _model is not None,
        "model_load_error": _model_load_error,
        "model_version": MODEL_VERSION,
        "auth_required": bool(API_KEY),
    }


@app.get("/model_info")
def model_info() -> dict:
    return {
        "model_version": MODEL_VERSION,
        "decision_threshold": DECISION_THRESHOLD,
        "threshold_basis": "cost-optimal: minimises fraud losses x4.41 plus false-alarm cost 9.2% (notebook 01)",
        "expected_feature_columns": EXPECTED_FEATURE_COLUMNS,
        "max_batch": MAX_BATCH,
        "model_loaded": _model is not None,
    }


@app.post("/score", response_model=ScoreResponse)
def score(req: TransactionRequest) -> ScoreResponse:
    res = _score([req])[0]
    logger.info("[%s] decision=%s latency_ms=%.3f", res.request_id, res.decision, res.latency_ms)
    return res


@app.post("/score/batch", response_model=list[ScoreResponse])
def score_batch(req: BatchRequest) -> list[ScoreResponse]:
    if len(req.transactions) > MAX_BATCH:
        raise HTTPException(status_code=413, detail=f"batch larger than {MAX_BATCH} transactions")
    return _score(req.transactions)


@app.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
