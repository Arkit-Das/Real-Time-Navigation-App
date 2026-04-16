"""
Mobile Compatibility API

Exposes Flask routes that match the existing Flutter contracts.
"""

from __future__ import annotations

from datetime import datetime
from hashlib import sha1
from typing import Any

from flask import Blueprint, jsonify, request

from app.services.geocoding_service import GeocodingService
from app.services.mobile_assistant_service import MobileAssistantService
from app.services.mobile_route_planning_service import MobileRoutePlanningService
from app.services.mobile_saved_locations_service import MobileSavedLocationsService
from app.utils.logger import get_logger

mobile_bp = Blueprint("mobile_compat", __name__)
logger = get_logger(__name__)

_geocoding = GeocodingService()
_route_planner = MobileRoutePlanningService()
_assistant = MobileAssistantService()
_saved_locations = MobileSavedLocationsService()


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
    source = str(payload.get("source", "current_location")).strip() or "current_location"

    if len(user_input) < 2:
        return jsonify({"detail": "input is required"}), 400

    try:
        result = _assistant.build_plan(user_input=user_input, source=source)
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
