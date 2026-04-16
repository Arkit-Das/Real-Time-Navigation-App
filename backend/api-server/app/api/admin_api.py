"""
Admin API Blueprint

Backend-only control surface for monitoring, tuning, and lightweight reloads.
"""

from datetime import datetime

from flask import Blueprint, jsonify, request

from app.runtime_control import (
    collect_system_snapshot,
    reset_runtime_tuning,
    update_runtime_tuning,
)
from app.utils.logger import get_logger


admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")
logger = get_logger(__name__)


@admin_bp.route("/status", methods=["GET"])
def status() -> tuple:
    """Return a live backend snapshot."""
    snapshot = collect_system_snapshot()
    return jsonify(
        {
            "success": True,
            "data": {
                "service": "rtnai-admin",
                "snapshot": snapshot,
            },
            "error": None,
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }
    ), 200


@admin_bp.route("/tuning", methods=["GET", "POST"])
def tuning() -> tuple:
    """Read or update runtime tuning knobs."""
    if request.method == "GET":
        snapshot = collect_system_snapshot()
        return jsonify(
            {
                "success": True,
                "data": snapshot["tuning"],
                "error": None,
                "timestamp": datetime.utcnow().isoformat() + "Z",
            }
        ), 200

    payload = request.get_json(silent=True) or {}
    try:
        updated = update_runtime_tuning(payload)
    except ValueError as exc:
        return jsonify(
            {
                "success": False,
                "data": None,
                "error": {
                    "code": "INVALID_TUNING",
                    "message": str(exc),
                },
                "timestamp": datetime.utcnow().isoformat() + "Z",
            }
        ), 400

    logger.info("Runtime tuning updated")
    return jsonify(
        {
            "success": True,
            "data": updated,
            "error": None,
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }
    ), 200


@admin_bp.route("/reset", methods=["POST"])
def reset() -> tuple:
    """Reset runtime tuning to defaults."""
    updated = reset_runtime_tuning()
    logger.info("Runtime tuning reset to defaults")
    return jsonify(
        {
            "success": True,
            "data": updated,
            "error": None,
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }
    ), 200
