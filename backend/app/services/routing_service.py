from __future__ import annotations

import asyncio
import datetime as dt
import math
import time
from urllib.parse import quote_plus

import httpx

from app.core.config import get_settings
from app.models.schemas import LatLng, RouteOption, RoutePlanResponse, RouteSummary
from app.services.maps_service import MapsService
from app.services.traffic_service import traffic_ratio_to_level


class RoutingService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.base_url = "https://router.project-osrm.org/route/v1/driving"
        self.maps_service = MapsService()
        self._route_cache_ttl_seconds = 300
        self._route_cache: dict[str, tuple[float, RoutePlanResponse]] = {}

    async def route_by_locations(
        self,
        source: str,
        destination: str,
        stops: list[str],
        optimize: bool,
        alternatives: bool,
    ) -> RoutePlanResponse:
        cache_key = self._build_cache_key(source, destination, stops, optimize, alternatives)
        now = time.time()
        cached = self._route_cache.get(cache_key)
        if cached and cached[0] > now:
            return cached[1]

        ordered_waypoints = list(stops)

        source_result, destination_result = await asyncio.gather(
            self._resolve_location(source),
            self._resolve_location(destination),
        )
        if not source_result or not destination_result:
            result = RoutePlanResponse(ordered_stops=stops, options=[])
            self._route_cache[cache_key] = (now + self._route_cache_ttl_seconds, result)
            return result

        source_coord = source_result
        destination_coord = destination_result

        stop_results = await asyncio.gather(*[self._resolve_location(stop) for stop in stops]) if stops else []
        stop_coords: list[tuple[str, list[float]]] = []
        for stop, coord in zip(stops, stop_results):
            if coord:
                stop_coords.append((stop, coord))

        ordered_waypoints = [name for name, _ in stop_coords]
        ordered_coordinates = [source_coord]
        ordered_coordinates.extend(coord for _, coord in stop_coords)
        ordered_coordinates.append(destination_coord)

        if optimize and len(stop_coords) > 1:
            nearest: list[tuple[str, list[float]]] = []
            remaining = stop_coords.copy()
            current = source_coord

            while remaining:
                next_stop = min(
                    remaining,
                    key=lambda s: (s[1][0] - current[0]) ** 2 + (s[1][1] - current[1]) ** 2,
                )
                nearest.append(next_stop)
                current = next_stop[1]
                remaining.remove(next_stop)

            ordered_waypoints = [name for name, _ in nearest]
            ordered_coordinates = [source_coord]
            ordered_coordinates.extend(coord for _, coord in nearest)
            ordered_coordinates.append(destination_coord)

        coord_string = ";".join(f"{c[0]},{c[1]}" for c in ordered_coordinates)
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(
                f"{self.base_url}/{coord_string}",
                params={
                    "alternatives": "true" if alternatives else "false",
                    "steps": "true",
                    "geometries": "geojson",
                    "overview": "full",
                },
            )
            response.raise_for_status()
            data = response.json()

        routes = data.get("routes", [])
        options: list[RouteOption] = []

        for idx, route in enumerate(routes):
            legs_raw = route.get("legs", [])
            legs: list[RouteSummary] = []
            total_distance = 0.0
            total_duration = 0.0
            total_traffic = 0.0

            for leg in legs_raw:
                distance = float(leg.get("distance", 0.0))
                duration = float(leg.get("duration", 0.0))
                traffic_penalty = max(0.0, duration * (0.05 + (idx * 0.03)))
                in_traffic = duration + traffic_penalty
                total_distance += distance
                total_duration += duration
                total_traffic += in_traffic

                eta = dt.datetime.now() + dt.timedelta(seconds=in_traffic)
                legs.append(
                    RouteSummary(
                        distance_meters=distance,
                        duration_seconds=duration,
                        duration_in_traffic_seconds=in_traffic,
                        eta_text=eta.strftime("%H:%M"),
                    )
                )

            ratio = (total_traffic / total_duration) if total_duration > 0 else 1.0
            level = traffic_ratio_to_level(ratio)

            geometry = route.get("geometry", {}).get("coordinates", [])
            points = [{"lng": p[0], "lat": p[1]} for p in geometry]
            options.append(
                RouteOption(
                    polyline=self._encode_polyline(points),
                    points=[LatLng(lat=p["lat"], lng=p["lng"]) for p in points],
                    summary=RouteSummary(
                        distance_meters=total_distance,
                        duration_seconds=total_duration,
                        duration_in_traffic_seconds=total_traffic,
                        eta_text=(dt.datetime.now() + dt.timedelta(seconds=total_traffic)).strftime("%H:%M"),
                    ),
                    traffic_level=level,
                    traffic_ratio=ratio,
                    legs=legs,
                )
            )

        result = RoutePlanResponse(ordered_stops=ordered_waypoints, options=options)
        self._route_cache[cache_key] = (now + self._route_cache_ttl_seconds, result)
        return result

    async def route_by_coordinates(
        self,
        source_lat: float,
        source_lng: float,
        destination_lat: float,
        destination_lng: float,
    ) -> RoutePlanResponse:
        source = f"{source_lat},{source_lng}"
        destination = f"{destination_lat},{destination_lng}"
        return await self.route_by_locations(source, destination, [], False, True)

    def _build_cache_key(
        self,
        source: str,
        destination: str,
        stops: list[str],
        optimize: bool,
        alternatives: bool,
    ) -> str:
        normalized_stops = "|".join(stop.strip().lower() for stop in stops)
        return f"{source.strip().lower()}::{destination.strip().lower()}::{normalized_stops}::{optimize}::{alternatives}"

    async def _resolve_location(self, query: str) -> list[float] | None:
        location = query.strip()
        if not location:
            return None

        if "," in location:
            parts = [p.strip() for p in location.split(",")]
            if len(parts) == 2:
                try:
                    lat = float(parts[0])
                    lng = float(parts[1])
                    return [lng, lat]
                except ValueError:
                    pass

        geocode = await self.maps_service.geocode_one(location)
        if not geocode:
            return None
        return [float(geocode["lng"]), float(geocode["lat"])]

    def _encode_polyline(self, points: list[dict]) -> str:
        def encode_value(value: int) -> str:
            value = ~(value << 1) if value < 0 else (value << 1)
            chunks: list[str] = []
            while value >= 0x20:
                chunks.append(chr((0x20 | (value & 0x1F)) + 63))
                value >>= 5
            chunks.append(chr(value + 63))
            return "".join(chunks)

        result: list[str] = []
        prev_lat = 0
        prev_lng = 0
        for point in points:
            lat = int(math.floor(point["lat"] * 1e5 + 0.5))
            lng = int(math.floor(point["lng"] * 1e5 + 0.5))
            result.append(encode_value(lat - prev_lat))
            result.append(encode_value(lng - prev_lng))
            prev_lat = lat
            prev_lng = lng
        return "".join(result)

