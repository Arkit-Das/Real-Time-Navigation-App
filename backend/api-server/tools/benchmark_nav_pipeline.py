"""
End-to-end backend benchmark: assistant parse → geocode/nearby → route planning.

Usage (from repo root or api-server dir):
  python tools/benchmark_nav_pipeline.py

Requires a warmed OSM graph for Jalgaon (uses disk cache after first download).
SLA: planning phase (after graph warm) must complete within PIPELINE_SLA_SECONDS (default 4).

Environment (optional):
  PIPELINE_SLA_SECONDS   default 4
  BENCHMARK_INPUT        default: Go to Railway station via ATM
  BENCHMARK_SOURCE_LAT   default 21.0120
  BENCHMARK_SOURCE_LON   default 75.5700
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

# api-server as cwd for imports
_API_ROOT = Path(__file__).resolve().parents[1]
if str(_API_ROOT) not in sys.path:
    sys.path.insert(0, str(_API_ROOT))

# Fast, SLA-friendly defaults for this benchmark (do not affect production unless set in shell)
os.environ.setdefault("FAST_ROUTE_PLAN", "1")
os.environ.setdefault("FAST_MAX_ROUTE_OPTIONS", "1")
os.environ.setdefault("ROUTING_GRAPH_RADIUS_CAP_M", "2600")
os.environ.setdefault("ROUTING_GRAPH_RADIUS_FLOOR_M", "1000")
os.environ.setdefault("ROUTING_GRAPH_RADIUS_FRAC", "0.48")
os.environ.setdefault("ROUTING_USE_FLUID", "1")


def main() -> int:
    from app.runtime_control import ensure_backend_paths, update_runtime_tuning
    from app.services.graph_warmup import blocking_warm_graph
    from app.services.mobile_assistant_service import MobileAssistantService

    ensure_backend_paths()
    # Rule-based intent only for stable sub-second parse in CI / lab.
    update_runtime_tuning({"ai_use_llm": False})

    city = os.getenv("BENCHMARK_WARM_CITY", "Jalgaon, Maharashtra, India")
    t_w0 = time.perf_counter()
    blocking_warm_graph(city)
    warm_s = time.perf_counter() - t_w0

    user_input = os.getenv(
        "BENCHMARK_INPUT",
        "Go to Railway station via ATM",
    ).strip()
    lat = float(os.getenv("BENCHMARK_SOURCE_LAT", "21.0120"))
    lon = float(os.getenv("BENCHMARK_SOURCE_LON", "75.5700"))
    source = f"{lat:.6f},{lon:.6f}"
    origin_display = os.getenv("BENCHMARK_ORIGIN_LABEL", "Benchmark origin (GCOEJ area)")

    svc = MobileAssistantService()
    sla = float(os.getenv("PIPELINE_SLA_SECONDS", "4"))

    t0 = time.perf_counter()
    result = svc.build_plan(
        user_input,
        source=source,
        origin_display=origin_display,
    )
    plan_s = time.perf_counter() - t0

    route = result.get("route") or {}
    options = route.get("options") or []
    opt0 = options[0] if options else {}
    summary = opt0.get("summary") or {}

    report = {
        "input": user_input,
        "origin_returned": result.get("origin"),
        "destination": result.get("destination"),
        "waypoints": result.get("waypoints"),
        "warm_seconds": round(warm_s, 3),
        "plan_seconds": round(plan_s, 3),
        "sla_seconds": sla,
        "hour_of_day": time.localtime().tm_hour,
        "distance_meters": summary.get("distance_meters"),
        "duration_seconds": summary.get("duration_seconds"),
        "graph_path_edges": summary.get("graph_path_edges"),
        "routing_engine": opt0.get("routing_engine"),
        "traffic_level": opt0.get("traffic_level"),
        "options_count": len(options),
    }
    print(json.dumps(report, indent=2))

    if plan_s > sla:
        print(
            f"\nFAIL: plan_seconds {plan_s:.3f} exceeded SLA {sla}s "
            f"(warm_seconds {warm_s:.3f} excluded from SLA).",
            file=sys.stderr,
        )
        return 1

    if not options:
        print("\nFAIL: no route options returned.", file=sys.stderr)
        return 1

    print(f"\nOK: pipeline plan phase {plan_s:.3f}s <= {sla}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
