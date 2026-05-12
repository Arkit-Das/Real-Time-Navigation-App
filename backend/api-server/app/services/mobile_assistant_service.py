from __future__ import annotations

import re
from typing import Any
from concurrent.futures import ThreadPoolExecutor, as_completed

from app.runtime_control import ensure_backend_paths, get_runtime_tuning
from app.services.geocoding_service import GeocodingService
from app.services.mobile_route_planning_service import MobileRoutePlanningService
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
        self._geocoding = GeocodingService()
        self._route_planner = MobileRoutePlanningService()

        tuning = get_runtime_tuning()
        if NavigationIntentAgent is not None:
            self._agent = NavigationIntentAgent(
                use_llm=tuning.ai_use_llm,
                fallback_to_rules=tuning.ai_fallback_to_rules,
            )

    def build_plan(
        self,
        user_input: str,
        source: str,
        origin_display: str | None = None,
    ) -> dict[str, Any]:
        parsed = self._parse(user_input)

        routing_source = (source or "").strip()
        display_origin = (origin_display or "").strip() or routing_source

        waypoints_raw = parsed.get("waypoints", [])
        stops: list[str | None] = []
        category_waypoints: list[tuple[int, str]] = []

        for idx, wp in enumerate(waypoints_raw):
            wp_text = wp if isinstance(wp, str) else wp.get("text", "")
            wp_resolve = wp.get("resolve_type", "geocode") if isinstance(wp, dict) else "geocode"
            wp_type = wp.get("place_type", "") if isinstance(wp, dict) else ""

            if wp_text.lower().strip() in GeocodingService.PLACE_CATEGORIES:
                wp_resolve = "nearby_search"
                wp_type = wp_text.lower().strip()

            if wp_resolve == "nearby_search" and wp_type:
                category_waypoints.append((idx, wp_type))
                stops.append(None)
            else:
                stops.append(wp_text)

        anchor = self._anchor_latlon(routing_source)
        clat, clon = anchor if anchor else (None, None)

        if category_waypoints and clat is not None and clon is not None:
            with ThreadPoolExecutor(max_workers=4) as executor:
                futures = {
                    executor.submit(self._geocoding.search_nearby, clat, clon, wp_type, 1500): idx
                    for idx, wp_type in category_waypoints
                }
                for future in as_completed(futures):
                    idx = futures[future]
                    try:
                        nearby = future.result()
                    except Exception as exc:
                        logger.warning(f"Nearby search for waypoint failed: {exc}")
                        continue
                    if nearby:
                        best = nearby[0]
                        stops[idx] = f"{best['lat']},{best['lon']}"
                    else:
                        wp_type = dict(category_waypoints).get(idx, "")
                        logger.warning(f"No nearby {wp_type} found within 1500m")

        stops = [item for item in stops if item]

        dest_raw = parsed.get("destination", "")
        dest_resolve = parsed.get("destination_resolve_type", "geocode")

        if dest_raw.lower().strip() in GeocodingService.PLACE_CATEGORIES:
            dest_resolve = "nearby_search"

        destination = dest_raw

        if dest_resolve == "nearby_search":
            dest_type = parsed.get("destination_place_type", dest_raw.lower().strip())
            try:
                if clat is None or clon is None:
                    raise ValueError("No anchor coordinates for destination nearby search")
                nearby = self._geocoding.search_nearby(clat, clon, dest_type, radius_m=2000)
                if nearby:
                    best = nearby[0]
                    destination = f"{best['lat']},{best['lon']}"
            except Exception as exc:
                logger.warning(f"Destination nearby search failed: {exc}")

        intent_summary = (
            f"Route from current location to {dest_raw}"
            + (
                f" via {', '.join([w.get('text','') if isinstance(w,dict) else w for w in waypoints_raw])}."
                if waypoints_raw
                else "."
            )
        )

        try:
            route_result = self._route_planner.plan_route(
                source=routing_source,
                destination=destination,
                stops=stops,
                optimize=True,
                alternatives=True,
            )
        except Exception as exc:
            logger.error(f"Route planning in assistant failed: {exc}")
            route_result = {"options": [], "ordered_stops": []}

        return {
            "module": "navigation_assistant",
            "intent_summary": intent_summary,
            "origin": display_origin,
            "destination": destination,
            "waypoints": [w.get("text", "") if isinstance(w, dict) else w for w in waypoints_raw],
            "route": route_result,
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

    @staticmethod
    def _latlon_from_string(value: str) -> tuple[float, float] | None:
        m = re.match(
            r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$",
            (value or "").strip(),
        )
        if not m:
            return None
        return float(m.group(1)), float(m.group(2))

    def _anchor_latlon(self, routing_source: str) -> tuple[float, float] | None:
        direct = self._latlon_from_string(routing_source)
        if direct:
            return direct
        normalized = (routing_source or "").strip().lower()
        if normalized in ("", "current_location", "current location"):
            return None
        geo = self._geocoding.geocode(routing_source.strip())
        if geo:
            return float(geo["lat"]), float(geo["lon"])
        return None

    def _parse(self, text: str) -> dict[str, Any]:
        cleaned = (text or "").strip()
        if not cleaned:
            return {
                "origin": None,
                "origin_resolve_type": "current_location",
                "destination": None,
                "destination_resolve_type": "geocode",
                "destination_place_type": "",
                "waypoints": [],
                "preferences": {},
            }

        if self._agent is None:
            return self._fallback_parse(cleaned)

        try:
            parsed = self._agent.parse(cleaned)

            origin_payload = getattr(parsed, "origin", None)
            destination_payload = getattr(parsed, "destination", None)
            waypoints_payload = getattr(parsed, "waypoints", [])

            origin = self._extract_text(origin_payload)
            destination = self._extract_text(destination_payload)

            origin_resolve = "current_location"
            if isinstance(origin_payload, dict):
                origin_resolve = origin_payload.get("resolve_type", "current_location")

            destination_resolve = "geocode"
            destination_place_type = ""
            if isinstance(destination_payload, dict):
                destination_resolve = destination_payload.get("resolve_type", "geocode")
                destination_place_type = destination_payload.get("place_type", "")

            waypoints_raw = []
            for item in waypoints_payload:
                wp = self._extract_text(item)
                if isinstance(item, dict):
                    waypoints_raw.append({
                        "text": wp,
                        "resolve_type": item.get("resolve_type", "geocode"),
                        "place_type": item.get("place_type", ""),
                        "order": item.get("order", 1),
                    })
                elif wp:
                    waypoints_raw.append({"text": wp, "resolve_type": "geocode", "place_type": ""})

            if not destination and waypoints_raw:
                last = waypoints_raw.pop(-1)
                destination = last.get("text")
                destination_resolve = last.get("resolve_type", "geocode")
                destination_place_type = last.get("place_type", "")

            return {
                "origin": origin,
                "origin_resolve_type": origin_resolve,
                "destination": destination,
                "destination_resolve_type": destination_resolve,
                "destination_place_type": destination_place_type,
                "waypoints": waypoints_raw,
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
            "origin_resolve_type": "current_location" if origin is None else "geocode",
            "destination": destination,
            "destination_resolve_type": "geocode",
            "destination_place_type": "",
            "waypoints": waypoints,
            "preferences": preferences,
        }

    def _extract_text(self, payload) -> str | None:
        if payload is None:
            return None
        if isinstance(payload, str):
            return payload.strip() or None
        if isinstance(payload, dict):
            text = payload.get("text") or payload.get("name") or ""
            return str(text).strip() or None
        return None

    def _infer_destination(self, text: str) -> str | None:
        match = re.search(r"\bto\s+(.+?)(?:\bvia\b|\bthrough\b|\bthen\b|$)", text, flags=re.IGNORECASE)
        if not match:
            return None
        value = match.group(1).strip(" ,.!?")
        return value or None
