from __future__ import annotations

import re
from typing import Any

from app.runtime_control import ensure_backend_paths, get_runtime_tuning
from app.utils.logger import get_logger

ensure_backend_paths()

logger = get_logger(__name__)

try:
    from intent_agent.agent import NavigationIntentAgent
except Exception:  # pragma: no cover - defensive fallback
    NavigationIntentAgent = None


class MobileAssistantService:
    """Assistant endpoints compatible with the Flutter mobile schema."""

    def __init__(self) -> None:
        self._agent = None

        tuning = get_runtime_tuning()
        if NavigationIntentAgent is not None:
            self._agent = NavigationIntentAgent(
                use_llm=tuning.ai_use_llm,
                fallback_to_rules=tuning.ai_fallback_to_rules,
            )

    def build_plan(self, user_input: str, source: str) -> dict[str, Any]:
        parsed = self._parse(user_input)

        origin = parsed.get("origin") or source or "current_location"
        destination = parsed.get("destination") or self._infer_destination(user_input) or source
        waypoint_names = parsed.get("waypoints", [])
        preferences = parsed.get("preferences", {})

        waypoints_payload = [
            {
                "name": name,
                "type": "custom",
                "priority": idx + 1,
            }
            for idx, name in enumerate(waypoint_names)
        ]

        constraints = {
            "avoid_traffic": bool(preferences.get("avoid_traffic", False)),
            "avoid_toll": bool(preferences.get("avoid_tolls", False)),
            "avoid_construction": False,
            "fastest_route": preferences.get("route_type", "fastest") == "fastest",
        }

        intent_summary = (
            f"Route from {origin} to {destination}"
            + (f" with stops: {', '.join(waypoint_names)}." if waypoint_names else ".")
        )

        return {
            "module": "navigation_assistant",
            "intent_summary": intent_summary,
            "origin": origin,
            "destination": destination,
            "waypoints": waypoints_payload,
            "constraints": constraints,
            "route_strategy": "stop_optimized",
            "final_route_order": [origin, *waypoint_names, destination],
            "assistant_notes": "Mission parsed and converted to an ordered route plan.",
            "ui_action": {
                "screen": "map_screen",
                "draw_route": True,
                "show_eta": True,
                "highlight_stops": True,
                "enable_navigation_mode": True,
            },
        }

    def build_chat_response(
        self,
        query: str,
        current_location: dict[str, float] | None = None,
        current_city: str | None = None,
    ) -> dict[str, Any]:
        normalized = (query or "").strip().lower()

        active_mode = "standard"
        if "satellite" in normalized:
            active_mode = "satellite"
        elif "terrain" in normalized:
            active_mode = "terrain"
        elif "3d" in normalized:
            active_mode = "3d"
        elif "traffic" in normalized:
            active_mode = "traffic"

        response_text = "I can help with routes, places, and map controls."
        if "traffic" in normalized:
            response_text = "Traffic mode enabled for your current map session."
        elif "satellite" in normalized:
            response_text = "Satellite view enabled."
        elif "terrain" in normalized:
            response_text = "Terrain view enabled."
        elif "3d" in normalized:
            response_text = "3D map view enabled."

        return {
            "module": "smart_chatbot",
            "response_type": "text",
            "response_text": response_text,
            "data": [],
            "suggestions": [
                "Show traffic near me",
                "Enable 3D view",
                "Plan route to railway station",
                "Open saved places",
            ],
            "context_actions": {
                "open_map": True,
                "search_location": query,
                "start_navigation": False,
                "open_routes": "route" in normalized or "navigate" in normalized,
                "open_saved": "saved" in normalized,
                "enable_voice_input": True,
            },
            "ui_config": {
                "map_style": "google_maps",
                "enable_3d_view": True,
                "enable_traffic_layer": active_mode == "traffic",
                "available_map_modes": ["standard", "satellite", "terrain", "3d", "traffic"],
                "show_chat_icon": True,
                "chat_icon_position": "bottom_right",
                "show_bottom_bar": True,
                "bottom_bar_items": ["voice", "routes", "saved"],
                "active_map_mode": active_mode,
            },
        }

    def _parse(self, text: str) -> dict[str, Any]:
        cleaned = (text or "").strip()
        if not cleaned:
            return {
                "origin": None,
                "destination": None,
                "waypoints": [],
                "preferences": {},
            }

        if self._agent is None:
            return self._fallback_parse(cleaned)

        try:
            parsed = self._agent.parse(cleaned)
            origin = self._extract_text(parsed.origin)
            destination = self._extract_text(parsed.destination)
            waypoints = [self._extract_text(item) for item in parsed.waypoints]
            waypoints = [item for item in waypoints if item]

            if not destination and waypoints:
                destination = waypoints.pop(-1)

            return {
                "origin": origin,
                "destination": destination,
                "waypoints": waypoints,
                "preferences": parsed.preferences or {},
            }
        except Exception as exc:
            logger.warning(f"Assistant agent parse failed, using fallback: {exc}")
            return self._fallback_parse(cleaned)

    def _fallback_parse(self, text: str) -> dict[str, Any]:
        normalized = text.lower()

        origin = None
        origin_match = re.search(r"\bfrom\s+(.+?)\s+to\s+", text, flags=re.IGNORECASE)
        if origin_match:
            origin = origin_match.group(1).strip(" ,.!?")

        destination = self._infer_destination(text)

        waypoints: list[str] = []
        for match in re.finditer(r"\b(?:via|through|then)\s+([^.;]+)", text, flags=re.IGNORECASE):
            value = match.group(1).strip(" ,.!?")
            if value:
                waypoints.extend(part.strip(" ,.!?") for part in re.split(r"\band\b|,", value, flags=re.IGNORECASE) if part.strip())

        preferences = {
            "avoid_traffic": "avoid traffic" in normalized or "less traffic" in normalized,
            "avoid_tolls": "avoid toll" in normalized or "no toll" in normalized,
            "route_type": "fastest" if "fast" in normalized else "balanced",
        }

        return {
            "origin": origin,
            "destination": destination,
            "waypoints": waypoints,
            "preferences": preferences,
        }

    def _extract_text(self, payload: dict[str, Any] | None) -> str | None:
        if not payload:
            return None
        text = payload.get("text")
        if text is None:
            return None
        value = str(text).strip()
        return value or None

    def _infer_destination(self, text: str) -> str | None:
        match = re.search(r"\bto\s+(.+?)(?:\bvia\b|\bthrough\b|\bthen\b|$)", text, flags=re.IGNORECASE)
        if not match:
            return None
        value = match.group(1).strip(" ,.!?")
        return value or None
