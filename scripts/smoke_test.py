#!/usr/bin/env python3
"""Smoke test for a running FraudShield API - local container, staging or production.

    python scripts/smoke_test.py --url https://fraudshield.example.com --key "$FRAUDSHIELD_API_KEY"

Checks, in order: liveness, readiness (fingerprint-verified model loaded), the API key is enforced, the
cost-optimal threshold is in force, a clearly normal transaction PASSes and a strongly anomalous one is FLAGGED
with SHAP reasons, the request id is returned, security headers are set, and Prometheus metrics are exposed.
The two transactions are synthetic (no customer data); their expected decisions come from the released model.
Standard library only, so it runs anywhere. Exit code 0 = all checks passed.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

THRESHOLD = 0.04430724903309097
COLS = [f"V{i}" for i in range(1, 29)] + ["Amount"]
NORMAL = dict({c: 0.0 for c in COLS[:-1]}, Amount=50.0)  # released model: probability ~0.00001 -> PASS
ANOMALOUS = dict(  # released model: probability ~0.95 -> FLAG
    zip(
        COLS,
        [
            0.57,
            -3.508,
            -2.241,
            -2.008,
            -2.463,
            -0.964,
            -1.528,
            -1.848,
            -1.203,
            -1.983,
            1.18,
            -1.849,
            -1.805,
            -3.71,
            -2.543,
            -0.853,
            -3.335,
            -4.158,
            -1.968,
            -0.629,
            -1.958,
            -2.336,
            -3.858,
            -1.548,
            -1.339,
            -3.782,
            -0.865,
            -1.234,
            1.0,
        ],
    )
)


def call(base: str, path: str, key: str | None = None, body: dict | None = None, rid: str | None = None):
    req = urllib.request.Request(base.rstrip("/") + path, method="POST" if body is not None else "GET")
    if body is not None:
        req.data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    if key:
        req.add_header("X-API-Key", key)
    if rid:
        req.add_header("X-Request-ID", rid)
    try:
        with urllib.request.urlopen(
            req, timeout=20
        ) as r:  # nosec B310 - URL is the operator's own deployment
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read().decode()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default=os.environ.get("FRAUDSHIELD_URL", "http://127.0.0.1:8000"))
    ap.add_argument("--key", default=os.environ.get("FRAUDSHIELD_API_KEY", ""))
    a = ap.parse_args()
    failures: list[str] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        print(f"{'PASS' if ok else 'FAIL'}  {name}{('  - ' + detail) if detail and not ok else ''}")
        if not ok:
            failures.append(name)

    s, _, b = call(a.url, "/health")
    check("liveness /health", s == 200, b[:200])
    s, _, b = call(a.url, "/ready")
    check("readiness /ready (verified model loaded)", s == 200, b[:200])
    if a.key:
        s, _, _ = call(a.url, "/model_info", key="definitely-wrong")
        check("API key enforced (wrong key -> 401)", s == 401, f"got {s}")
    s, _, b = call(a.url, "/model_info", key=a.key)
    info = json.loads(b) if s == 200 else {}
    check(
        "cost-optimal threshold in force", abs(info.get("decision_threshold", 0) - THRESHOLD) < 1e-12, b[:200]
    )
    s, h, b = call(a.url, "/score", key=a.key, body={"features": NORMAL}, rid="smoke-normal")
    r = json.loads(b) if s == 200 else {}
    check("normal transaction -> PASS", r.get("decision") == "PASS", b[:200])
    check(
        "request id returned",
        h.get("x-request-id") == "smoke-normal" and r.get("request_id") == "smoke-normal",
    )
    check(
        "security headers set",
        h.get("x-content-type-options") == "nosniff" and "content-security-policy" in h,
    )
    s, _, b = call(a.url, "/score", key=a.key, body={"features": ANOMALOUS, "explain": True})
    r = json.loads(b) if s == 200 else {}
    check(
        "anomalous transaction -> FLAG with 5 SHAP reasons",
        r.get("decision") == "FLAG" and len(r.get("top_contributions") or []) == 5,
        b[:200],
    )
    s, _, b = call(a.url, "/metrics")
    check("Prometheus metrics exposed", s == 200 and "fs_decisions_total" in b and "fs_model_loaded" in b)
    print(f"\n{'ALL CHECKS PASSED' if not failures else f'{len(failures)} CHECK(S) FAILED'} against {a.url}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
