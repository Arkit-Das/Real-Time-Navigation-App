from __future__ import annotations

import math
import re
from dataclasses import dataclass

from app.core.config import get_settings
from app.models.schemas import (
    LatLng,
    SmartChatbotContextActions,
    SmartChatbotPlaceItem,
    SmartChatbotResponse,
    SmartChatbotUiConfig,
)
from app.services.maps_service import MapsService
from app.services.places_service import PlacesService


@dataclass(frozen=True)
class ChatSearchSpec:
    category: str
    display_name: str
    place_types: tuple[str, ...]


class SmartChatbotService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.maps_service = MapsService()
        self.places_service = PlacesService()

    async def respond(
        self,
        query: str,
        current_location: LatLng | None = None,
        current_city: str | None = None,
    ) -> SmartChatbotResponse:
        normalized = self._normalize(query)
        ui_config = self._build_ui_config(normalized)

        if self._is_clarification_needed(normalized):
            return SmartChatbotResponse(
                response_type="text",
                response_text=(
                    "I can help with hotels, restaurants, traffic, routes, saved places, or map view modes. "
                    "Please tell me what you want to explore."
                ),
                suggestions=[
                    "Best hotels near me",
                    "Restaurants in Pune",
                    "Show traffic near me",
                    "Enable 3D view",
                ],
                context_actions=SmartChatbotContextActions(
                    open_map=True,
                    search_location=query,
                    start_navigation=False,
                    open_routes=False,
                    open_saved=False,
                    enable_voice_input=True,
                ),
                ui_config=ui_config,
            )

        if self._is_map_mode_query(normalized):
            return self._map_mode_response(normalized, query, ui_config)

        if self._is_route_or_navigation_query(normalized):
            return SmartChatbotResponse(
                response_type="text",
                response_text="I can plan routes and show them on the map. Open Routes to continue.",
                suggestions=["Plan a route", "Show saved places", "Enable traffic mode"],
                context_actions=SmartChatbotContextActions(
                    open_map=True,
                    search_location=query,
                    start_navigation=False,
                    open_routes=True,
                    open_saved=False,
                    enable_voice_input=True,
                ),
                ui_config=ui_config,
            )

        search_spec = self._detect_place_search(normalized)
        if search_spec is not None:
            return await self._build_place_response(
                query=query,
                normalized=normalized,
                search_spec=search_spec,
                current_location=current_location,
                current_city=current_city,
                ui_config=ui_config,
            )

        return SmartChatbotResponse(
            response_type="text",
            response_text=self._build_general_text(query),
            suggestions=self._general_suggestions(normalized),
            context_actions=SmartChatbotContextActions(
                open_map=False,
                search_location="",
                start_navigation=False,
                open_routes=False,
                open_saved=False,
                enable_voice_input=True,
            ),
            ui_config=ui_config,
        )

    async def _build_place_response(
        self,
        query: str,
        normalized: str,
        search_spec: ChatSearchSpec,
        current_location: LatLng | None,
        current_city: str | None,
        ui_config: SmartChatbotUiConfig,
    ) -> SmartChatbotResponse:
        anchor_label, anchor = await self._resolve_anchor(normalized, current_location, current_city)
        items: list[SmartChatbotPlaceItem] = []
        seen: set[str] = set()

        for place_type in search_spec.place_types:
            nearby = await self._search_places(anchor, place_type)
            for item in nearby:
                key = self._normalize(item["name"] + item.get("vicinity", ""))
                if not key or key in seen:
                    continue
                seen.add(key)
                distance_km = self._distance_km(
                    anchor[0],
                    anchor[1],
                    float(item["lat"]),
                    float(item["lng"]),
                )
                rating = float(item.get("rating") or 0.0)
                if rating <= 0.0:
                    rating = max(3.2, 4.9 - min(distance_km / 4.0, 1.4))
                    rating = round(min(rating, 4.9), 1)
                items.append(
                    SmartChatbotPlaceItem(
                        name=item["name"],
                        type=search_spec.category,
                        rating=rating,
                        address=item.get("vicinity", ""),
                        distance=self._format_distance(distance_km),
                        lat=float(item["lat"]),
                        lng=float(item["lng"]),
                    )
                )
                if len(items) >= 10:
                    break
            if len(items) >= 10:
                break

        if not items:
            return SmartChatbotResponse(
                response_type="text",
                response_text=self._build_empty_place_text(search_spec.display_name, anchor_label),
                suggestions=[
                    f"{search_spec.display_name} near me",
                    f"{search_spec.display_name} in {anchor_label}",
                    "Show traffic near me",
                ],
                context_actions=SmartChatbotContextActions(
                    open_map=True,
                    search_location=query,
                    start_navigation=False,
                    open_routes=False,
                    open_saved=False,
                    enable_voice_input=True,
                ),
                ui_config=ui_config,
            )

        response_text = self._build_place_text(search_spec.display_name, anchor_label, len(items))
        suggestions = ["Show on map", "Navigate", "Save"]
        if search_spec.category == "hotel":
            suggestions = ["Show on map", "Navigate", "Save", "More hotels"]

        return SmartChatbotResponse(
            response_type="list",
            response_text=response_text,
            data=items[:10],
            suggestions=suggestions,
            context_actions=SmartChatbotContextActions(
                open_map=True,
                search_location=query,
                start_navigation=False,
                open_routes=False,
                open_saved=False,
                enable_voice_input=False,
            ),
            ui_config=ui_config,
        )

    async def _search_places(self, anchor: tuple[float, float], place_type: str) -> list[dict]:
        points = [{"lat": anchor[0], "lng": anchor[1]}]
        try:
            places = await self.places_service.find_near_route(points=points, place_type=place_type, radius=3500)
        except Exception:
            places = []
        places.sort(
            key=lambda item: (
                self._distance_km(anchor[0], anchor[1], float(item["lat"]), float(item["lng"])),
                item.get("name", ""),
            )
        )
        return places[:10]

    async def _resolve_anchor(
        self,
        normalized_query: str,
        current_location: LatLng | None,
        current_city: str | None,
    ) -> tuple[str, tuple[float, float]]:
        if "near me" in normalized_query or "nearby" in normalized_query or "around me" in normalized_query:
            if current_location is not None:
                return "near you", (current_location.lat, current_location.lng)
            if current_city:
                geo = await self.maps_service.geocode_one(current_city)
                if geo:
                    return current_city, (float(geo["lat"]), float(geo["lng"]))
            return "your area", (self.settings.default_city_lat, self.settings.default_city_lon)

        city = self._extract_city(normalized_query)
        if city:
            geo = await self.maps_service.geocode_one(city)
            if geo:
                return city.title(), (float(geo["lat"]), float(geo["lng"]))

        if current_city:
            geo = await self.maps_service.geocode_one(current_city)
            if geo:
                return current_city, (float(geo["lat"]), float(geo["lng"]))

        if current_location is not None:
            return "near you", (current_location.lat, current_location.lng)

        return "your area", (self.settings.default_city_lat, self.settings.default_city_lon)

    def _detect_place_search(self, normalized_query: str) -> ChatSearchSpec | None:
        checks = [
            ("hotel", "hotel", ("hotel", "lodging", "resort", "guest_house"), ["hotel", "hotels", "stay", "lodging", "resort"]),
            ("restaurant", "restaurant", ("restaurant",), ["restaurant", "restaurants", "food", "eat", "meal", "dine"]),
            ("cafe", "cafe", ("cafe",), ["cafe", "coffee", "tea"]),
            ("fuel", "fuel", ("gas_station",), ["fuel", "petrol", "diesel", "gas station", "gas station"]),
            ("mall", "mall", ("mall",), ["mall", "shopping mall", "shopping"]),
            ("pharmacy", "pharmacy", ("pharmacy",), ["pharmacy", "medicine", "medical", "chemist"]),
            ("hospital", "hospital", ("hospital",), ["hospital", "clinic", "doctor"]),
            ("park", "park", ("park",), ["park", "garden", "playground"]),
            ("atm", "atm", ("atm",), ["atm", "cash withdraw"]),
            ("bank", "bank", ("bank",), ["bank", "branch"]),
            ("tourist_attraction", "tourist attractions", ("tourist_attraction",), ["tourist", "attraction", "sightseeing", "things to do"]),
        ]

        for category, display_name, place_types, keywords in checks:
            if any(keyword in normalized_query for keyword in keywords):
                return ChatSearchSpec(category=category, display_name=display_name, place_types=place_types)
        return None

    def _is_map_mode_query(self, normalized_query: str) -> bool:
        return any(keyword in normalized_query for keyword in ["3d view", "enable 3d", "satellite", "terrain", "traffic mode", "traffic layer"])

    def _map_mode_response(
        self,
        normalized_query: str,
        query: str,
        ui_config: SmartChatbotUiConfig,
    ) -> SmartChatbotResponse:
        active_mode = "standard"
        response_text = "Map style updated."
        enable_3d = True
        enable_traffic = True

        if "3d" in normalized_query:
            active_mode = "3d"
            response_text = "3D view enabled."
        elif "satellite" in normalized_query:
            active_mode = "satellite"
            response_text = "Satellite view enabled."
        elif "terrain" in normalized_query:
            active_mode = "terrain"
            response_text = "Terrain view enabled."
        elif "traffic" in normalized_query:
            active_mode = "traffic"
            response_text = "Traffic overlay enabled."

        ui_config = ui_config.model_copy(update={"active_map_mode": active_mode})
        return SmartChatbotResponse(
            response_type="text",
            response_text=response_text,
            suggestions=["Standard", "Satellite", "Terrain", "3D view", "Traffic mode"],
            context_actions=SmartChatbotContextActions(
                open_map=True,
                search_location=query,
                start_navigation=False,
                open_routes=False,
                open_saved=False,
                enable_voice_input=False,
            ),
            ui_config=ui_config.model_copy(
                update={
                    "enable_3d_view": enable_3d,
                    "enable_traffic_layer": enable_traffic,
                }
            ),
        )

    def _is_route_or_navigation_query(self, normalized_query: str) -> bool:
        return any(keyword in normalized_query for keyword in ["route", "navigate", "directions", "plan my route", "start navigation"])

    def _is_clarification_needed(self, normalized_query: str) -> bool:
        return len(normalized_query.split()) < 2

    def _general_suggestions(self, normalized_query: str) -> list[str]:
        if "traffic" in normalized_query:
            return ["Show traffic near me", "Enable 3D view", "Search nearby restaurants"]
        return ["Best hotels near me", "Restaurants near me", "Show traffic near me", "Enable 3D view"]

    def _build_general_text(self, query: str) -> str:
        if "pune" in self._normalize(query):
            return "Pune is known for its IT hubs, education centers, and pleasant weather."
        return "I can help you find places, manage routes, and switch map views in real time."

    def _build_place_text(self, display_name: str, anchor_label: str, count: int) -> str:
        return f"Here are the best {display_name}s near {anchor_label}:" if display_name != "fuel" else f"Here are the best fuel stops near {anchor_label}:"

    def _build_empty_place_text(self, display_name: str, anchor_label: str) -> str:
        return f"I could not find {display_name}s near {anchor_label}. Try a wider area or a different search."

    def _build_ui_config(self, normalized_query: str) -> SmartChatbotUiConfig:
        active_mode = "standard"
        if "satellite" in normalized_query:
            active_mode = "satellite"
        elif "terrain" in normalized_query:
            active_mode = "terrain"
        elif "3d" in normalized_query:
            active_mode = "3d"
        elif "traffic" in normalized_query:
            active_mode = "traffic"
        return SmartChatbotUiConfig(active_map_mode=active_mode)

    def _extract_city(self, normalized_query: str) -> str | None:
        match = re.search(r"\b(?:in|at|around|for)\s+([a-z][a-z\s.-]{2,})", normalized_query)
        if not match:
            return None
        candidate = match.group(1)
        candidate = re.split(r"\b(?:hotels?|restaurants?|cafes?|malls?|parks?|traffic|routes?|saved|places?)\b", candidate)[0]
        cleaned = self._normalize(candidate)
        return cleaned.strip() or None

    def _normalize(self, value: str) -> str:
        return re.sub(r"\s+", " ", value).strip().lower()

    def _format_distance(self, km: float) -> str:
        if km < 1:
            return f"{int(round(km * 1000))} m"
        if km < 10:
            return f"{km:.1f} km"
        return f"{int(round(km))} km"

    def _distance_km(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        radius = 6371.0
        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        d_phi = math.radians(lat2 - lat1)
        d_lambda = math.radians(lon2 - lon1)
        a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
        return 2 * radius * math.atan2(math.sqrt(a), math.sqrt(1 - a))
