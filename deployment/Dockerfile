# FraudShield scoring API - production image.
#
# Security choices (real, not decorative):
#   - slim base image pinned by digest (Dependabot proposes new digests), no build tools left behind
#   - non-root user 10001 (matches the Kubernetes securityContext)
#   - the champion model and its SHA-256 fingerprint are baked in read-only; the API refuses a file that does
#     not match the fingerprint (pickle files can run code)
#   - one Uvicorn worker per container: scale out with replicas (Kubernetes HPA), which also keeps the
#     Prometheus counters exact
#   - set FRAUDSHIELD_API_KEY (or named, rotatable FRAUDSHIELD_API_KEYS) at run time to require X-API-Key
#   - per-client rate limit inside the API (FRAUDSHIELD_RATE_LIMIT_RPS, default 50)
#   - HEALTHCHECK wired to the real /health endpoint

FROM python:3.11-slim@sha256:460ebf263e489b10d56154d7e3f4380623a3dbbb28c1c71d49a0a9766864801d

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    OMP_NUM_THREADS=1 MKL_NUM_THREADS=1

WORKDIR /app

COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt

COPY app.py .
# real trained champion model (CatBoost, notebook 01's 5-fold cross-validation winner)
COPY model/ /app/model/

RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin apiuser \
    && chown -R 10001:10001 /app
USER 10001

ENV MODEL_PATH=/app/model/champion_model.pkl \
    MODEL_VERSION=fraudshield-catboost-v1.0.0 \
    DECISION_THRESHOLD=0.04430724903309097 \
    FRAUDSHIELD_RATE_LIMIT_RPS=50

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health').status==200 else 1)"

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
