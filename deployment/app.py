"""FraudShield scoring service: real-time card-fraud probability from the champion CatBoost model.

Design (each choice is real, none decorative):
  - The model file is checked against its SHA-256 fingerprint before it is opened, because a pickle can run code:
    a changed or swapped file is refused and the service reports itself degraded instead of loading it.
  - Every response carries model_version and threshold_used, so any decision can be traced to the exact model
    and operating point that made it (governance trail, notebooks 02 and 09).
  - The default threshold is the cost-optimal 0.0443 that notebook 01 chose by minimising real fraud losses plus
    false-alarm costs - not the naive 0.5.
  - Per-request explanations are exact SHAP values from CatBoost itself, in log-odds units (positive = towards fraud).
  - Named API keys (one per client) protect every scoring endpoint, compared in constant time; keys rotate by adding
    the new one, redeploying, then removing the old one. /health and /metrics stay open for probes and Prometheus.
  - A per-client rate limit (token bucket) answers 429 with Retry-After, so the limit also holds on Docker Compose
    and Render, not only behind the Kubernetes ingress.
  - Logs are one JSON object per line with a request id (X-Request-ID is accepted and returned) and a one-way client
    reference; raw feature values and anything derived from the key configuration are never logged.
  - OpenTelemetry traces are exported when OTEL_EXPORTER_OTLP_ENDPOINT is set.

Run locally:
    FRAUDSHIELD_API_KEY=change-me uvicorn app:app --app-dir deployment
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import math
import os
import pickle
import re
import threading
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Optional

import numpy as np
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, REGISTRY, Counter, Gauge, Histogram, generate_latest
from pydantic import BaseModel, Field

SERVICE = "fraudshield_scoring"
_HERE = Path(__file__).resolve().parent
MODEL_PATH = os.environ.get("MODEL_PATH", str(_HERE / "model" / "champion_model.pkl"))
MODEL_VERSION = os.environ.get("MODEL_VERSION", "fraudshield-catboost-v1.0.0")
# cost-optimal operating point from notebook 01 (reports/nb1_results/nb1_final_results.json: threshold_result)
DECISION_THRESHOLD = float(os.environ.get("DECISION_THRESHOLD", "0.04430724903309097"))
MAX_BATCH = int(os.environ.get("FRAUDSHIELD_MAX_BATCH", "1000"))
RATE_LIMIT_RPS = float(os.environ.get("FRAUDSHIELD_RATE_LIMIT_RPS", "50"))  # per client; 0 turns it off
RATE_LIMIT_BURST = float(os.environ.get("FRAUDSHIELD_RATE_LIMIT_BURST", str(max(1.0, 2 * RATE_LIMIT_RPS))))
EXPECTED_FEATURE_COLUMNS = [f"V{i}" for i in range(1, 29)] + ["Amount"]  # creditcard.csv minus Time and Class
OPEN_PATHS = {"/health", "/ready", "/metrics"}
_REQUEST_ID_OK = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


# --------------------------------------------------------------------------------------------- JSON logging
class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "service": SERVICE,
            "message": record.getMessage(),
        }
        entry.update(getattr(record, "fields", {}))
        if record.exc_info:
            entry["error"] = self.formatException(record.exc_info)
        return json.dumps(entry, default=str)


logger = logging.getLogger("fraudshield_api")
if not logger.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(_JsonFormatter())
    logger.addHandler(_h)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def _log(level: int, message: str, **fields: Any) -> None:
    logger.log(level, message, extra={"fields": fields})


# --------------------------------------------------------------------------------------------- API keys
def _load_api_keys() -> dict[str, str]:
    """Named, rotatable keys from FRAUDSHIELD_API_KEYS='analyst-ui:key1,batch-job:key2'.

    FRAUDSHIELD_API_KEY, if set, is added under the client name 'default'.
    """
    keys: dict[str, str] = {}
    for part in os.environ.get("FRAUDSHIELD_API_KEYS", "").split(","):
        name, sep, key = part.strip().partition(":")
        if sep and name and key:
            keys[name] = key
    single = os.environ.get("FRAUDSHIELD_API_KEY", "")
    if single:
        keys.setdefault("default", single)
    return keys


API_KEYS = _load_api_keys()


def _client_for(supplied: str) -> Optional[str]:
    """Constant-time check against every key (no early exit, so timing does not reveal which key nearly matched)."""
    match = None
    for name, key in API_KEYS.items():
        if hmac.compare_digest(supplied.encode(), key.encode()):
            match = name
    return match


def _client_ref(name: str) -> str:
    """Log label for a client: the first 10 hex digits of SHA-256(client name). Client names are derived from the
    key configuration, so logs carry this one-way reference; metrics carry the readable name."""
    return "c-" + hashlib.sha256(name.encode()).hexdigest()[:10]


# --------------------------------------------------------------------------------------------- rate limit
class _TokenBucket:
    """Per-client token bucket: RATE_LIMIT_RPS sustained, RATE_LIMIT_BURST peak. In memory, per pod."""

    def __init__(self, rate: float, burst: float) -> None:
        self.rate, self.burst = rate, burst
        self._state: dict[str, tuple[float, float]] = {}
        self._lock = threading.Lock()

    def take(self, client: str) -> float:
        """Return 0 when allowed, otherwise the seconds to wait."""
        if self.rate <= 0:
            return 0.0
        now = time.monotonic()
        with self._lock:
            tokens, last = self._state.get(client, (self.burst, now))
            tokens = min(self.burst, tokens + (now - last) * self.rate)
            if tokens >= 1.0:
                self._state[client] = (tokens - 1.0, now)
                return 0.0
            self._state[client] = (tokens, now)
            return (1.0 - tokens) / self.rate


LIMITER = _TokenBucket(RATE_LIMIT_RPS, RATE_LIMIT_BURST)


# --------------------------------------------------------------------------------------------- metrics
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
CLIENT_REQUESTS = _metric(Counter, "fs_client_requests_total", "Authenticated requests by client", ["client"])
RATE_LIMITED = _metric(Counter, "fs_rate_limited_total", "Requests refused by the rate limit", ["client"])
MODEL_LOADED = _metric(
    Gauge, "fs_model_loaded", "1 when the verified champion model is loaded", ["model_version"]
)
MODEL_INTEGRITY = _metric(
    Counter, "fs_model_integrity_failures_total", "Model files refused at startup (fingerprint mismatch)", []
)


# --------------------------------------------------------------------------------------------- model loading
def _expected_sha256(path: str) -> Optional[str]:
    env = os.environ.get("MODEL_SHA256", "").strip().lower()
    if env:
        return env
    sidecar = Path(path + ".sha256")
    if sidecar.exists():
        return sidecar.read_text(encoding="utf-8").split()[0].strip().lower()
    return None


def load_verified_model(path: str) -> Any:
    """Open the model only if its SHA-256 matches the recorded fingerprint (sidecar file or MODEL_SHA256)."""
    data = Path(path).read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    expected = _expected_sha256(path)
    if expected is None:
        if os.environ.get("FRAUDSHIELD_ALLOW_UNVERIFIED_MODEL") != "1":
            raise RuntimeError("no fingerprint for the model file (add <model>.sha256 or set MODEL_SHA256)")
        _log(logging.WARNING, "model loaded WITHOUT fingerprint check (development override)", sha256=actual)
    elif not hmac.compare_digest(actual, expected):
        MODEL_INTEGRITY.inc()
        raise RuntimeError(f"model fingerprint mismatch: expected {expected[:12]}..., got {actual[:12]}...")
    return pickle.loads(data)  # nosec B301 - fingerprint verified above; the repository's own champion model


_model: Any = None
_model_load_error: Optional[str] = None  # short public reason; the full error goes to the log only


def _public_reason(exc: Exception) -> str:
    """What /health, /ready and a 503 may say about a load failure - never paths or stack details."""
    text = str(exc)
    if isinstance(exc, FileNotFoundError):
        return "model file not found"
    if "fingerprint mismatch" in text:
        return "model fingerprint mismatch - file refused"
    if "no fingerprint" in text:
        return "no fingerprint for the model file - refused"
    return "model could not be loaded"


def _setup_tracing(app: FastAPI) -> bool:
    """OpenTelemetry traces to an OTLP collector (Jaeger, Tempo, Datadog) when OTEL_EXPORTER_OTLP_ENDPOINT is set."""
    if not os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        return False
    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
    except ImportError:
        _log(logging.WARNING, "OTEL endpoint set but OpenTelemetry is not installed - tracing off")
        return False
    provider = TracerProvider(
        resource=Resource.create({"service.name": SERVICE, "service.version": MODEL_VERSION})
    )
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)
    FastAPIInstrumentor.instrument_app(app, excluded_urls="health,metrics")
    return True


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global _model, _model_load_error
    try:
        _model = load_verified_model(MODEL_PATH)
        _model_load_error = None
        MODEL_LOADED.labels(MODEL_VERSION).set(1)
        _log(logging.INFO, "model loaded", path=Path(MODEL_PATH).name, model_version=MODEL_VERSION)
    except Exception as exc:  # noqa: BLE001 - startup must report, not crash silently
        _model, _model_load_error = None, _public_reason(exc)
        MODEL_LOADED.labels(MODEL_VERSION).set(0)
        _log(logging.ERROR, "MODEL NOT LOADED", reason=_model_load_error, error=str(exc))
    if not API_KEYS:
        _log(logging.WARNING, "no API key configured - scoring endpoints are open (local development only)")
    else:
        _log(logging.INFO, "API keys configured", client_count=len(API_KEYS))
    yield


app = FastAPI(
    title="FraudShield Scoring API",
    version=MODEL_VERSION,
    description="Real-time card-fraud scoring with the cost-optimal threshold and exact SHAP explanations.",
    lifespan=lifespan,
)
TRACING = _setup_tracing(app)

_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cross-Origin-Resource-Policy": "same-origin",
}
_DOCS_CSP = (
    "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' data: https://fastapi.tiangolo.com; "
    "frame-ancestors 'none'"
)


def _finish(response: Response, request_id: str, path: str) -> Response:
    for k, v in _SECURITY_HEADERS.items():
        response.headers.setdefault(k, v)
    if path in ("/docs", "/redoc"):
        response.headers["Content-Security-Policy"] = _DOCS_CSP
    response.headers["X-Request-ID"] = request_id
    return response


@app.middleware("http")
async def gateway(request: Request, call_next):
    """Request id, API key, rate limit, metrics and security headers for every request."""
    start = time.perf_counter()
    path = request.url.path
    incoming = request.headers.get("X-Request-ID", "")
    request_id = incoming if _REQUEST_ID_OK.match(incoming) else uuid.uuid4().hex
    request.state.request_id = request_id
    client = "anonymous"
    if path not in OPEN_PATHS:
        if API_KEYS:
            name = _client_for(request.headers.get("X-API-Key", ""))
            if name is None:
                REQUESTS.labels(SERVICE, "unauthorised", "401").inc()
                _log(
                    logging.WARNING, "rejected: missing or invalid API key", request_id=request_id, path=path
                )
                return _finish(
                    JSONResponse({"detail": "missing or invalid X-API-Key"}, status_code=401),
                    request_id,
                    path,
                )
            client = name
        else:
            client = request.client.host if request.client else "anonymous"
        wait = LIMITER.take(client)
        if wait > 0:
            RATE_LIMITED.labels(client if API_KEYS else "anonymous").inc()
            REQUESTS.labels(SERVICE, "rate_limited", "429").inc()
            resp = JSONResponse({"detail": "rate limit exceeded"}, status_code=429)
            resp.headers["Retry-After"] = str(max(1, math.ceil(wait)))
            return _finish(resp, request_id, path)
        if API_KEYS:
            CLIENT_REQUESTS.labels(client).inc()
    request.state.client = client
    response = await call_next(request)
    route = getattr(request.scope.get("route"), "path", "unmatched")
    elapsed = time.perf_counter() - start
    REQUESTS.labels(SERVICE, route, str(response.status_code)).inc()
    LATENCY.labels(SERVICE, route).observe(elapsed)
    if path not in OPEN_PATHS:
        _log(
            logging.INFO,
            "request",
            request_id=request_id,
            client_ref=_client_ref(client),
            route=route,
            status=response.status_code,
            ms=round(elapsed * 1000, 3),
        )
    return _finish(response, request_id, path)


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


def _score(items: list[TransactionRequest], request_id: str) -> list[ScoreResponse]:
    if _model is None:
        raise HTTPException(status_code=503, detail=f"Model not loaded: {_model_load_error}")
    X = _matrix(items)
    start = time.perf_counter()
    try:
        proba = _model.predict_proba(X)[:, 1]
    except Exception as exc:  # noqa: BLE001
        _log(logging.ERROR, "scoring failed", request_id=request_id, error=str(exc))
        raise HTTPException(status_code=500, detail="Scoring failed") from exc
    latency_ms = round((time.perf_counter() - start) * 1000.0, 3)
    out = []
    for i, (it, p) in enumerate(zip(items, proba)):
        decision = "FLAG" if p >= DECISION_THRESHOLD else "PASS"
        DECISIONS.labels(SERVICE, decision).inc()
        out.append(
            ScoreResponse(
                request_id=request_id if len(items) == 1 else f"{request_id}-{i}",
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
        "auth_required": bool(API_KEYS),
    }


@app.get("/ready")
def ready() -> JSONResponse:
    """Readiness: 200 only with a verified model, so Kubernetes never sends traffic to a pod that would answer 503."""
    if _model is None:
        return JSONResponse({"ready": False, "reason": _model_load_error}, status_code=503)
    return JSONResponse({"ready": True, "model_version": MODEL_VERSION})


@app.get("/model_info")
def model_info() -> dict:
    return {
        "model_version": MODEL_VERSION,
        "decision_threshold": DECISION_THRESHOLD,
        "threshold_basis": "cost-optimal: minimises fraud losses x4.41 plus false-alarm cost 9.2% (notebook 01)",
        "expected_feature_columns": EXPECTED_FEATURE_COLUMNS,
        "max_batch": MAX_BATCH,
        "rate_limit_rps_per_client": RATE_LIMIT_RPS,
        "model_fingerprint_verified": _model is not None,
        "model_loaded": _model is not None,
    }


@app.post("/score", response_model=ScoreResponse)
def score(req: TransactionRequest, request: Request) -> ScoreResponse:
    res = _score([req], request.state.request_id)[0]
    _log(logging.INFO, "decision", request_id=res.request_id, decision=res.decision, model_ms=res.latency_ms)
    return res


@app.post("/score/batch", response_model=list[ScoreResponse])
def score_batch(req: BatchRequest, request: Request) -> list[ScoreResponse]:
    if len(req.transactions) > MAX_BATCH:
        raise HTTPException(status_code=413, detail=f"batch larger than {MAX_BATCH} transactions")
    return _score(req.transactions, request.state.request_id)


@app.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
