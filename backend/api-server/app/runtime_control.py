"""
Runtime Control

Centralizes backend path setup, live tuning knobs, and monitoring helpers.
This lets the API server talk to the AI and routing engines without a frontend.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from importlib import util as importlib_util
from pathlib import Path
from threading import Lock
from typing import Any
import platform
import sys


BACKEND_ROOT = Path(__file__).resolve().parents[2]
AI_ENGINE_PATH = BACKEND_ROOT / "ai-engine"
ROUTING_ENGINE_PATH = BACKEND_ROOT / "routing-engine"

_lock = Lock()


def ensure_backend_paths() -> None:
    """Add engine directories to sys.path so package imports resolve."""
    for path in (str(AI_ENGINE_PATH), str(ROUTING_ENGINE_PATH)):
        if path not in sys.path:
            sys.path.insert(0, path)


@dataclass
class RuntimeTuning:
    """Mutable runtime knobs for the backend services."""

    ai_use_llm: bool = True
    ai_fallback_to_rules: bool = True
    routing_base_weight: str = "length"
    routing_default_speed_kmh: float = 30.0
    routing_use_fluid_routing: bool = True
    geocoding_mode: str = "hybrid"
    enable_mock_fallback: bool = True


_DEFAULT_TUNING = RuntimeTuning()
_CURRENT_TUNING = replace(_DEFAULT_TUNING)


def _coerce_value(field_name: str, value: Any) -> Any:
    if field_name in {"ai_use_llm", "ai_fallback_to_rules", "routing_use_fluid_routing", "enable_mock_fallback"}:
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "on"}
        raise ValueError(f"{field_name} must be a boolean")

    if field_name == "routing_default_speed_kmh":
        return float(value)

    return str(value)


def get_runtime_tuning() -> RuntimeTuning:
    """Return a copy of the current tuning state."""
    with _lock:
        return replace(_CURRENT_TUNING)


def update_runtime_tuning(payload: dict[str, Any]) -> dict[str, Any]:
    """Update tuning values from an admin payload."""
    with _lock:
        for key, value in payload.items():
            if not hasattr(_CURRENT_TUNING, key):
                raise ValueError(f"Unsupported tuning key: {key}")
            setattr(_CURRENT_TUNING, key, _coerce_value(key, value))

        return asdict(_CURRENT_TUNING)


def reset_runtime_tuning() -> dict[str, Any]:
    """Reset all tuning values back to defaults."""
    with _lock:
        global _CURRENT_TUNING
        _CURRENT_TUNING = replace(_DEFAULT_TUNING)
        return asdict(_CURRENT_TUNING)


def collect_dependency_status() -> dict[str, str]:
    """Report whether the main dependencies are importable."""
    modules = [
        "flask",
        "flask_cors",
        "networkx",
        "osmnx",
        "google.generativeai",
        "langgraph",
        "langchain",
        "langchain_google_genai",
        "pydantic",
        "requests",
        "redis",
        "psycopg2",
    ]

    status: dict[str, str] = {}
    for module_name in modules:
        status[module_name] = "available" if importlib_util.find_spec(module_name) else "missing"
    return status


def collect_system_snapshot() -> dict[str, Any]:
    """Return a backend snapshot for monitoring and tuning."""
    ensure_backend_paths()

    return {
        "python": sys.version,
        "platform": platform.platform(),
        "backend_root": str(BACKEND_ROOT),
        "ai_engine_path": str(AI_ENGINE_PATH),
        "routing_engine_path": str(ROUTING_ENGINE_PATH),
        "paths_present": {
            "ai_engine": AI_ENGINE_PATH.exists(),
            "routing_engine": ROUTING_ENGINE_PATH.exists(),
        },
        "tuning": asdict(get_runtime_tuning()),
        "dependencies": collect_dependency_status(),
    }


# Make engine imports work as soon as this module is imported.
ensure_backend_paths()
