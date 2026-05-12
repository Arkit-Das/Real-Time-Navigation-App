"""
Mobile Compatibility API

Exposes Flask routes that match the existing Flutter contracts.
"""

from __future__ import annotations

from datetime import datetime
from hashlib import sha1
import re
from typing import Any

from flask import Blueprint, jsonify, request

from app.services.geocoding_service import GeocodingService
from app.services.mobile_assistant_service import MobileAssistantService
from app.services.mobile_route_planning_service import MobileRoutePlanningService
from app.services.mobile_saved_locations_service import MobileSavedLocationsService
from app.utils.logger import get_logger

mobile_bp = Blueprint("mobile_compat", __name__)
logger = get_logger(__name__)

_SOURCE_LATLON = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$")

_geocoding = GeocodingService()
_route_planner = MobileRoutePlanningService()
_assistant = MobileAssistantService()
_saved_locations = MobileSavedLocationsService()


@mobile_bp.route("/graph/warm", methods=["POST"])
def graph_warm() -> tuple:
    """
    Pre-download and cache the OSM road graph for the device's current coordinates.

    Runs asynchronously by default so the app stays responsive; GraphLoader still
    persists graphs under GRAPH_CACHE_DIR. Sets the active warm graph for routing.
    """
    payload = request.get_json(silent=True) or {}
    try:
        lat = float(payload.get("lat"))
        lon = float(payload.get("lng", payload.get("lon")))
    except (TypeError, ValueError):
        return jsonify({"detail": "lat and lng (or lon) are required numbers"}), 400

    run_async = payload.get("async", True)
    if isinstance(run_async, str):
        run_async = run_async.strip().lower() not in {"0", "false", "no"}

    from app.services.graph_warmup import warm_graph_for_device_location

    if run_async:
        warm_graph_for_device_location(lat, lon, background=True)
        return jsonify(
            {
                "status": "accepted",
                "message": "Road graph warm started for device location (async).",
            }
        ), 202

    try:
        info = warm_graph_for_device_location(lat, lon, background=False)
    except Exception as exc:
        logger.error(f"/graph/warm failed: {exc}")
        return jsonify({"detail": "Graph warm failed"}), 502

    return jsonify(info or {"status": "ok"}), 200


@mobile_bp.route("/health", methods=["GET"])
def health() -> tuple:
    return jsonify(
        {
            "status": "ok",
            "service": "rtnai-mobile-compat",
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }
    ), 200


@mobile_bp.route("/map/geocode", methods=["POST"])
def map_geocode() -> tuple:
    payload = request.get_json(silent=True) or {}
    query = str(payload.get("query", "")).strip()
    if len(query) < 2:
        return jsonify({"results": []}), 200

    results = _geocoding.autocomplete(query, limit=8)
    return jsonify(
        {
            "results": [
                {
                    "formatted_address": item.get("address") or item.get("name") or query,
                    "place_id": _place_id(item),
                    "lat": float(item["lat"]),
                    "lng": float(item["lon"]),
                }
                for item in results
                if item.get("lat") is not None and item.get("lon") is not None
            ]
        }
    ), 200


@mobile_bp.route("/map/reverse-geocode", methods=["POST"])
def map_reverse_geocode() -> tuple:
    payload = request.get_json(silent=True) or {}

    try:
        lat = float(payload.get("lat"))
        lng = float(payload.get("lng"))
    except (TypeError, ValueError):
        return jsonify({"detail": "lat and lng are required numeric fields"}), 400

    result = _geocoding.reverse_geocode(lat, lng)
    return jsonify(
        {
            "formatted_address": result.get("address") or result.get("name") or "Unknown location",
            "place_id": result.get("place_id") or _place_id({"lat": lat, "lon": lng}),
            "location": {
                "lat": lat,
                "lng": lng,
            },
        }
    ), 200


@mobile_bp.route("/map/autocomplete", methods=["GET"])
def map_autocomplete() -> tuple:
    query = str(request.args.get("query", "")).strip()
    if len(query) < 2:
        return jsonify({"results": []}), 200

    results = _geocoding.autocomplete(query, limit=8)
    return jsonify(
        {
            "results": [
                {
                    "description": item.get("address") or item.get("name") or query,
                    "place_id": _place_id(item),
                }
                for item in results
            ]
        }
    ), 200


@mobile_bp.route("/route/plan", methods=["POST"])
def route_plan() -> tuple:
    payload = request.get_json(silent=True) or {}

    source = str(payload.get("source", "")).strip()
    destination = str(payload.get("destination", "")).strip()

    if not source or not destination:
        return jsonify({"detail": "source and destination are required"}), 400

    stops_raw = payload.get("stops", [])
    stops = [str(item).strip() for item in stops_raw if str(item).strip()]

    optimize = bool(payload.get("optimize", True))
    alternatives = bool(payload.get("alternatives", True))

    try:
        result = _route_planner.plan_route(
            source=source,
            destination=destination,
            stops=stops,
            optimize=optimize,
            alternatives=alternatives,
        )
        return jsonify(result), 200
    except ValueError as exc:
        return jsonify({"detail": str(exc)}), 400
    except Exception as exc:  # pragma: no cover - defensive path
        logger.error(f"/route/plan failed: {exc}")
        return jsonify({"detail": "Route planning failed"}), 502


@mobile_bp.route("/assistant/plan", methods=["POST"])
def assistant_plan() -> tuple:
    payload = request.get_json(silent=True) or {}

    user_input = str(payload.get("input", "")).strip()

    source_payload = payload.get("source", "current_location")
    source = "current_location"
    if isinstance(source_payload, dict):
        lat = source_payload.get("lat") or source_payload.get("latitude")
        lon = source_payload.get("lon") or source_payload.get("lng") or source_payload.get("longitude")
        if lat is not None and lon is not None:
            source = f"{lat},{lon}"
    elif isinstance(source_payload, str):
        source = source_payload.strip() or "current_location"

    current_location = payload.get("current_location")
    if source == "current_location" and current_location:
        if isinstance(current_location, dict):
            lat = current_location.get("lat") or current_location.get("latitude")
            lon = current_location.get("lon") or current_location.get("lng") or current_location.get("longitude")
            if lat is not None and lon is not None:
                source = f"{lat},{lon}"
        elif isinstance(current_location, str):
            if current_location.strip():
                source = current_location.strip()

    # When the client sends a human-readable origin plus device coordinates,
    # use GPS for nearby search and routing while keeping the label for display.
    origin_display: str | None = None
    if isinstance(current_location, dict):
        dlat = current_location.get("lat") or current_location.get("latitude")
        dlon = current_location.get("lon") or current_location.get("lng") or current_location.get("longitude")
        if dlat is not None and dlon is not None and not _SOURCE_LATLON.match(source):
            origin_display = source
            source = f"{float(dlat):.6f},{float(dlon):.6f}"

    if len(user_input) < 2:
        return jsonify({"detail": "input is required"}), 400

    try:
        result = _assistant.build_plan(
            user_input=user_input,
            source=source,
            origin_display=origin_display,
        )
        return jsonify(result), 200
    except Exception as exc:  # pragma: no cover - defensive path
        logger.error(f"/assistant/plan failed: {exc}")
        return jsonify({"detail": "Assistant planning failed"}), 502


@mobile_bp.route("/assistant/chat", methods=["POST"])
def assistant_chat() -> tuple:
    payload = request.get_json(silent=True) or {}

    query = str(payload.get("query", "")).strip()
    if len(query) < 2:
        return jsonify({"detail": "query is required"}), 400

    current_location = payload.get("current_location")
    current_city = payload.get("current_city")

    try:
        result = _assistant.build_chat_response(
            query=query,
            current_location=current_location,
            current_city=current_city,
        )
        return jsonify(result), 200
    except Exception as exc:  # pragma: no cover - defensive path
        logger.error(f"/assistant/chat failed: {exc}")
        return jsonify({"detail": "Assistant chat failed"}), 502


@mobile_bp.route("/debug/fluid-benchmark", methods=["GET"])
def fluid_benchmark() -> tuple:
    """
    Demonstrates Fluid Routing vs Static Routing.
    Shows time saved by fluid routing at current hour vs off-peak.
    Query params: start_lat, start_lon, end_lat, end_lon, hour (optional)
    """
    try:
        slat = float(request.args.get("start_lat", 21.0047))
        slon = float(request.args.get("start_lon", 75.5619))
        elat = float(request.args.get("end_lat", 21.0191))
        elon = float(request.args.get("end_lon", 75.5648))
        hour = int(request.args.get("hour", datetime.now().hour))
    except ValueError:
        return jsonify({"detail": "Invalid coordinates"}), 400

    from app.services.graph_warmup import get_warm_graph
    from app.services.traffic_state import get_traffic_state
    from graph.graph_loader import GraphLoader
    from routing.fluid_routing import FluidRouter
    from routing.penalty_model import PenaltyModel
    import networkx as nx

    graph = get_warm_graph()
    if graph is None:
        return jsonify({"detail": "Graph not loaded yet. Retry in 30s."}), 503

    loader = GraphLoader()
    start_node = loader.find_nearest_node(graph, slat, slon)
    end_node = loader.find_nearest_node(graph, elat, elon)
    traffic = get_traffic_state()

    pm = PenaltyModel()

    static_path = nx.shortest_path(graph, start_node, end_node, weight='length')
    static_time = sum(
        pm.estimate_travel_time_seconds(
            list(graph.get_edge_data(static_path[i], static_path[i + 1]).values())[0],
            hour=None,
            traffic_calibration=1.0,
        )
        for i in range(len(static_path) - 1)
    )
    static_dist = sum(
        list(graph.get_edge_data(static_path[i], static_path[i + 1]).values())[0].get('length', 0)
        for i in range(len(static_path) - 1)
    )

    fr = FluidRouter()
    fluid_result = fr.compute_fluid_route(
        graph=graph,
        start_node=start_node,
        end_node=end_node,
        route_type="balanced",
        hour_of_day=hour,
        traffic_calibration=traffic.get("city_traffic_ratio", 1.0),
    )

    time_saved = static_time - fluid_result.total_time
    pct_saved = (time_saved / max(static_time, 1)) * 100
    dist_overhead = fluid_result.total_distance - static_dist

    return jsonify({
        "test_hour": hour,
        "traffic_state": traffic,
        "static_route": {
            "algorithm": "Dijkstra (static edge length weights)",
            "distance_m": round(static_dist),
            "estimated_time_s": round(static_time),
            "node_count": len(static_path),
        },
        "fluid_route": {
            "algorithm": "A* (multi-factor Pt: time-of-day × traffic_calibration × condition)",
            "distance_m": round(fluid_result.total_distance),
            "estimated_time_s": round(fluid_result.total_time),
            "node_count": len(fluid_result.path),
            "penalties_applied": fluid_result.penalties_applied,
        },
        "comparison": {
            "time_saved_seconds": round(time_saved),
            "time_saved_percent": round(pct_saved, 1),
            "distance_overhead_m": round(dist_overhead),
            "fluid_is_faster": time_saved > 0,
            "conclusion": (
                f"Fluid route is {abs(pct_saved):.1f}% {'faster' if time_saved>0 else 'slower'} "
                f"despite being {abs(dist_overhead):.0f}m "
                f"{'longer' if dist_overhead>0 else 'shorter'}."
            ),
        },
        "graph_info": {
            "nodes": graph.number_of_nodes(),
            "edges": graph.number_of_edges(),
        }
    }), 200


@mobile_bp.route("/saved", methods=["GET"])
def list_saved_locations() -> tuple:
    rows = _saved_locations.list_all()
    return jsonify(rows), 200


@mobile_bp.route("/saved", methods=["POST"])
def create_saved_location() -> tuple:
    payload = request.get_json(silent=True) or {}

    name = str(payload.get("name", "")).strip()
    category = str(payload.get("category", "Favorite")).strip() or "Favorite"

    if len(name) < 2:
        return jsonify({"detail": "name is required"}), 400

    try:
        lat = float(payload.get("lat"))
        lng = float(payload.get("lng"))
    except (TypeError, ValueError):
        return jsonify({"detail": "lat and lng are required numeric fields"}), 400

    row = _saved_locations.create(name=name, lat=lat, lng=lng, category=category)
    return jsonify(row), 200


@mobile_bp.route("/saved/<string:location_id>", methods=["PATCH"])
def update_saved_location(location_id: str) -> tuple:
    payload = request.get_json(silent=True) or {}
    category = str(payload.get("category", "")).strip()

    if len(category) < 2:
        return jsonify({"detail": "category is required"}), 400

    row = _saved_locations.update_category(location_id=location_id, category=category)
    if row is None:
        return jsonify({"detail": "Saved location not found"}), 404

    return jsonify(row), 200


@mobile_bp.route("/saved/<string:location_id>", methods=["DELETE"])
def delete_saved_location(location_id: str) -> tuple:
    deleted = _saved_locations.delete(location_id=location_id)
    if not deleted:
        return jsonify({"detail": "Saved location not found"}), 404
    return jsonify({"deleted": True}), 200


def _place_id(item: dict[str, Any]) -> str:
    raw = f"{item.get('name', '')}|{item.get('lat', '')}|{item.get('lon', '')}|{item.get('address', '')}"
    return sha1(raw.encode("utf-8", errors="ignore")).hexdigest()[:16]
