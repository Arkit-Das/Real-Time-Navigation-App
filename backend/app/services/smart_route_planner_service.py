from __future__ import annotations

import asyncio
import re
from typing import Literal

from app.core.config import get_settings
from app.models.schemas import (
    LatLng,
    NavigationWaypoint,
    ParsedRouteIntent,
    SmartRouteOption,
    SmartRoutePlanResponse,
)
from app.services.maps_service import MapsService
from app.services.places_service import PlacesService
from app.services.routing_service import RoutingService

StopType = Literal["fuel", "food"]


class SmartRoutePlannerService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.maps_service = MapsService()
        self.places_service = PlacesService()
        self.routing_service = RoutingService()

    async def build_from_text(
        self,
        user_input: str,
        source: str,
        current_location: LatLng | None = None,
    ) -> SmartRoutePlanResponse:
        intent = self.parse_intent(user_input)
        effective_origin = await self._resolve_effective_origin(intent.origin, source, current_location)

        # Base route with explicit waypoints, used to search relevant utility stops along corridor.
        base_route = await self.routing_service.route_by_locations(
            source=effective_origin,
            destination=intent.destination,
            stops=intent.waypoints,
            optimize=True,
            alternatives=True,
        )

        injected_stops = await self._inject_stops_along_route(intent.stops, base_route)
        all_waypoints = self._dedupe_preserve_order(intent.waypoints + injected_stops)

        final_plan = await self.routing_service.route_by_locations(
            source=effective_origin,
            destination=intent.destination,
            stops=all_waypoints,
            optimize=True,
            alternatives=True,
        )

        routes = await self._format_route_options(
            plan=final_plan,
            origin=effective_origin,
            destination=intent.destination,
            ordered_stops=all_waypoints,
            requested_stop_types=intent.stops,
        )

        parsed = ParsedRouteIntent(
            origin=intent.origin if intent.origin else "current_location",
            destination=intent.destination,
            waypoints=intent.waypoints,
            stops=intent.stops,
            raw_text=user_input,
        )

        return SmartRoutePlanResponse(
            input_text=user_input,
            parsed=parsed,
            routes=routes,
        )

    def parse_intent(self, user_input: str) -> ParsedRouteIntent:
        origin = self._extract_origin(user_input)
        destination = self._extract_destination(user_input) or "destination"
        waypoints = self._extract_waypoints(user_input)

        normalized_destination = self._normalize(destination)
        waypoints = [w for w in waypoints if self._normalize(w) != normalized_destination]

        lower = user_input.lower()
        stops: list[StopType] = []
        if any(token in lower for token in ["fuel", "petrol", "diesel", "gas station"]):
            stops.append("fuel")
        if any(token in lower for token in ["food", "restaurant", "eat", "meal", "snack"]):
            stops.append("food")

        return ParsedRouteIntent(
            origin=origin or "current_location",
            destination=destination,
            waypoints=self._dedupe_preserve_order(waypoints),
            stops=stops,
            raw_text=user_input,
        )

    async def _resolve_effective_origin(
        self,
        parsed_origin: str,
        source: str,
        current_location: LatLng | None,
    ) -> str:
        if parsed_origin and parsed_origin != "current_location":
            return parsed_origin

        if current_location:
            return f"{current_location.lat},{current_location.lng}"

        if source and source != "current_location":
            return source

        return f"{self.settings.default_city_lat},{self.settings.default_city_lon}"

    async def _inject_stops_along_route(self, stop_types: list[str], base_route) -> list[str]:
        if not stop_types or not base_route.options:
            return []

        points = [p.model_dump() for p in base_route.options[0].points]
        if not points:
            return []

        tasks = []
        for stop in stop_types:
            place_type = "gas_station" if stop == "fuel" else "restaurant"
            tasks.append(self.places_service.find_near_route(points=points, place_type=place_type))

        results = await asyncio.gather(*tasks)
        injected: list[str] = []
        for stop_type, places in zip(stop_types, results):
            if not places:
                continue
            best = places[0]
            label = "Fuel Stop" if stop_type == "fuel" else "Food Stop"
            address = best.get("vicinity", "")
            name = best.get("name", label)
            display = f"{name}, {address}".strip(", ")
            if display:
                injected.append(display)
        return injected

    async def _format_route_options(
        self,
        plan,
        origin: str,
        destination: str,
        ordered_stops: list[str],
        requested_stop_types: list[str],
    ) -> list[SmartRouteOption]:
        if not plan.options:
            return []

        shortest_idx = min(
            range(len(plan.options)),
            key=lambda i: plan.options[i].summary.distance_meters,
        )
        least_traffic_idx = min(
            range(len(plan.options)),
            key=lambda i: plan.options[i].summary.duration_in_traffic_seconds,
        )

        waypoint_meta = await self._build_navigation_points(
            origin=origin,
            stops=ordered_stops,
            destination=destination,
            requested_stop_types=requested_stop_types,
        )

        routes: list[SmartRouteOption] = []
        for idx, option in enumerate(plan.options):
            route_type = "alternative"
            if idx == shortest_idx:
                route_type = "shortest"
            elif idx == least_traffic_idx:
                route_type = "least_traffic"

            routes.append(
                SmartRouteOption(
                    id=idx + 1,
                    type=route_type,
                    distance=self._format_distance(option.summary.distance_meters),
                    duration=self._format_duration(option.summary.duration_seconds),
                    traffic=option.traffic_level,
                    duration_in_traffic=self._format_duration(option.summary.duration_in_traffic_seconds),
                    waypoints=[w.name for w in waypoint_meta[1:-1]],
                    ordered_navigation_points=waypoint_meta,
                    path=option.polyline,
                    path_coordinates=option.points,
                )
            )

        return routes

    async def _build_navigation_points(
        self,
        origin: str,
        stops: list[str],
        destination: str,
        requested_stop_types: list[str],
    ) -> list[NavigationWaypoint]:
        names = [origin, *stops, destination]
        geocodes = await asyncio.gather(*[self.maps_service.geocode_one(name) for name in names])

        waypoints: list[NavigationWaypoint] = []
        for idx, (name, geo) in enumerate(zip(names, geocodes)):
            if geo:
                lat = float(geo["lat"])
                lng = float(geo["lng"])
            else:
                lat = 0.0
                lng = 0.0

            w_type = "waypoint"
            if idx == 0:
                w_type = "origin"
            elif idx == len(names) - 1:
                w_type = "destination"
            elif self._looks_like_fuel_stop(name, requested_stop_types):
                w_type = "fuel"
            elif self._looks_like_food_stop(name, requested_stop_types):
                w_type = "food"

            waypoints.append(
                NavigationWaypoint(
                    name=name,
                    type=w_type,
                    lat=lat,
                    lng=lng,
                )
            )

        return waypoints

    def _extract_origin(self, text: str) -> str | None:
        match = re.search(r"\bfrom\s+(.+?)\s+to\s+", text, flags=re.IGNORECASE)
        if not match:
            return None
        return self._clean_location(match.group(1))

    def _extract_destination(self, text: str) -> str | None:
        match = re.search(r"\bto\s+(.+)", text, flags=re.IGNORECASE)
        if not match:
            return None
        tail = match.group(1)
        splitters = [r"\bvia\b", r"\bthrough\b", r"\bpick\s+up\b", r"\bwith\b", r"\bavoid\b"]
        part = re.split("|".join(splitters), tail, maxsplit=1, flags=re.IGNORECASE)[0]
        return self._clean_location(part)

    def _extract_waypoints(self, text: str) -> list[str]:
        waypoints: list[str] = []
        for match in re.finditer(r"\b(?:via|through)\s+([^.;]+)", text, flags=re.IGNORECASE):
            segment = re.split(r"\bpick\s+up\b|\bwith\b|\bavoid\b", match.group(1), maxsplit=1, flags=re.IGNORECASE)[0]
            for token in re.split(r",|\band\b", segment, flags=re.IGNORECASE):
                location = self._clean_location(token)
                if location:
                    waypoints.append(location)
        return waypoints

    def _clean_location(self, value: str) -> str:
        cleaned = re.sub(r"\s+", " ", value).strip(" ,.!?")
        return re.sub(r"\s+", " ", cleaned).strip(" ,.!?")

    def _normalize(self, value: str) -> str:
        return re.sub(r"\s+", " ", value).strip().lower()

    def _dedupe_preserve_order(self, values: list[str]) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for value in values:
            key = self._normalize(value)
            if not key or key in seen:
                continue
            seen.add(key)
            result.append(value)
        return result

    def _looks_like_fuel_stop(self, name: str, requested_stop_types: list[str]) -> bool:
        if "fuel" not in requested_stop_types:
            return False
        token = self._normalize(name)
        return any(keyword in token for keyword in ["fuel", "petrol", "gas", "station"])

    def _looks_like_food_stop(self, name: str, requested_stop_types: list[str]) -> bool:
        if "food" not in requested_stop_types:
            return False
        token = self._normalize(name)
        return any(keyword in token for keyword in ["food", "restaurant", "cafe", "meal", "eat"])

    def _format_distance(self, distance_meters: float) -> str:
        return f"{distance_meters / 1000:.1f} km"

    def _format_duration(self, duration_seconds: float) -> str:
        total_minutes = int(round(duration_seconds / 60))
        hours = total_minutes // 60
        minutes = total_minutes % 60
        if hours == 0:
            return f"{minutes} min"
        return f"{hours} hr {minutes} min"
