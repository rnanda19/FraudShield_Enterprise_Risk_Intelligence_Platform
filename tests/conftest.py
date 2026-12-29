"""Shared test setup: make src/ importable and load the scoring service with the real champion model."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
MODEL = ROOT / "deployment" / "model" / "champion_model.pkl"


def load_module(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _clean_env():
    import os

    for k in (
        "FRAUDSHIELD_API_KEY",
        "FRAUDSHIELD_API_KEYS",
        "MODEL_SHA256",
        "FRAUDSHIELD_ALLOW_UNVERIFIED_MODEL",
        "FRAUDSHIELD_RATE_LIMIT_RPS",
        "FRAUDSHIELD_RATE_LIMIT_BURST",
        "OTEL_EXPORTER_OTLP_ENDPOINT",
    ):
        os.environ.pop(k, None)
