from __future__ import annotations

import math
import os
import re
from datetime import datetime, timedelta
from typing import Any
from concurrent.futures import ThreadPoolExecutor, as_completed

from app.services.geocoding_service import GeocodingService
from app.services.routing_service import RoutingService
from app.services.traffic_state import get_traffic_state


class MobileRoutePlanningService:
    """Builds route payloads compatible with the existing Flutter models."""

    def __init__(self) -> None:
        self.geocoding_service = GeocodingService()
        self.routing_service = RoutingService()

    def plan_route(
        self,
        source: str,
        destination: str,
        stops: list[str],
        optimize: bool = True,
        alternatives: bool = True,
    ) -> dict[str, Any]:
        hour_of_day = datetime.now().hour

        fast = os.getenv("FAST_ROUTE_PLAN", "").strip().lower() in {"1", "true", "yes", "on"}
        if fast:
            alternatives = False

        source_loc = self._resolve_location(source)
        if source_loc is None:
            raise ValueError("Unable to resolve source")

        bias = {"lat": float(source_loc["lat"]), "lon": float(source_loc["lon"])}

        stop_tasks = [(f"stop_{i}", s) for i, s in enumerate(stops)]
        dest_task = ("destination", destination)

        results: dict[str, dict[str, Any] | None] = {"source": source_loc}
        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = {
                executor.submit(self._resolve_location, value, bias): key
                for key, value in stop_tasks + [dest_task]
            }
            for future in as_completed(futures):
                key = futures[future]
                results[key] = future.result()

        destination_loc = results.get("destination")

        if source_loc is None or destination_loc is None:
            raise ValueError("Unable to resolve source or destination")

        resolved_stops = [
            results.get(f"stop_{i}")
            for i in range(len(stops))
            if results.get(f"stop_{i}") is not None
        ]

        src_dest_dist = self._distance(
            source_loc["lat"],
            source_loc["lon"],
            destination_loc["lat"],
            destination_loc["lon"],
        )
        min_distance_m = int(os.getenv("MIN_ROUTE_DISTANCE_METERS", "50"))
        if not resolved_stops and src_dest_dist < min_distance_m:
            raise ValueError(
                "Source and destination are less than {dist} meters apart. "
                "You may already be at your destination.".format(dist=min_distance_m)
            )

        primary_order = (
            self._optimize_stops(source_loc, resolved_stops)
            if optimize and len(resolved_stops) > 1
            else list(resolved_stops)
        )

        candidate_orders: list[list[dict[str, Any]]] = []
        self._append_unique_order(candidate_orders, primary_order)

        if alternatives:
            self._append_unique_order(candidate_orders, resolved_stops)
            if len(resolved_stops) > 1:
                self._append_unique_order(candidate_orders, list(reversed(resolved_stops)))

        if alternatives and len(candidate_orders) == 1:
            # Keep one additional variant for UI option switching even when stop order is identical.
            candidate_orders.append(list(candidate_orders[0]))

        if not candidate_orders:
            candidate_orders = [[]]

        max_opts = int(os.getenv("MAX_ROUTE_OPTIONS", "3"))
        if fast:
            max_opts = min(max_opts, int(os.getenv("FAST_MAX_ROUTE_OPTIONS", "1")))

        options: list[dict[str, Any]] = []
        for idx, stop_order in enumerate(candidate_orders[:max_opts]):
            route_option = self._build_option(
                source_loc=source_loc,
                destination_loc=destination_loc,
                stops=stop_order,
                use_fluid_routing=(idx == 0),
                hour_of_day=hour_of_day,
            )
            options.append(route_option)

        ordered_stops = [item["label"] for item in candidate_orders[0]]
        return {
            "ordered_stops": ordered_stops,
            "options": options,
        }

    def _build_option(
        self,
        source_loc: dict[str, Any],
        destination_loc: dict[str, Any],
        stops: list[dict[str, Any]],
        use_fluid_routing: bool,
        hour_of_day: int,
    ) -> dict[str, Any]:
        points = [source_loc, *stops, destination_loc]

        combined_polyline: list[list[float]] = []
        total_distance = 0.0
        total_duration = 0.0
        leg_engines: list[str] = []
        total_graph_edges = 0

        for i in range(len(points) - 1):
            start = points[i]
            end = points[i + 1]

            leg = self.routing_service.compute_leg(
                start_lat=float(start["lat"]),
                start_lon=float(start["lon"]),
                end_lat=float(end["lat"]),
                end_lon=float(end["lon"]),
                use_fluid_routing=use_fluid_routing,
                hour_of_day=hour_of_day,
            )

            polyline = leg.get("polyline", [])
            if combined_polyline and polyline:
                if combined_polyline[-1] == polyline[0]:
                    combined_polyline.extend(polyline[1:])
                else:
                    combined_polyline.extend(polyline)
            else:
                combined_polyline.extend(polyline)

            total_distance += float(leg.get("distance_m", 0.0))
            total_duration += float(leg.get("duration_s", 0.0))
            leg_engines.append(leg.get("routing_engine", ""))
            total_graph_edges += int(leg.get("path_edge_count", 0))

        traffic_ratio, traffic_label, traffic_color = self._get_real_traffic_info()
        duration_in_traffic = total_duration * traffic_ratio

        points_payload = [
            {
                "lat": float(coord[0]),
                "lng": float(coord[1]),
            }
            for coord in combined_polyline
            if isinstance(coord, list) and len(coord) == 2
        ]

        return {
            "polyline": combined_polyline,
            "points": points_payload,
            "summary": {
                "distance_meters": total_distance,
                "duration_seconds": total_duration,
                "duration_in_traffic_seconds": duration_in_traffic,
                "eta_text": (datetime.now() + timedelta(seconds=duration_in_traffic)).strftime("%H:%M"),
                "graph_path_edges": total_graph_edges,
                "hour_of_day": hour_of_day,
            },
            "traffic_level": traffic_label,
            "traffic_ratio": traffic_ratio,
            "traffic_color": traffic_color,
            "routing_engine": leg_engines[0] if leg_engines else "",
            "legs": [],
        }

    def _resolve_location(
        self,
        value: str,
        near: dict[str, float] | None = None,
    ) -> dict[str, Any] | None:
        query = (value or "").strip()
        if not query:
            return None

        match = re.match(r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$", query)
        if match:
            lat = float(match.group(1))
            lon = float(match.group(2))
            return {
                "label": query,
                "lat": lat,
                "lon": lon,
            }

        geocoded = self.geocoding_service.geocode(query, near=near)
        if not geocoded:
            return None

        return {
            "label": geocoded.get("formatted_address") or geocoded.get("name") or query,
            "lat": float(geocoded.get("lat")),
            "lon": float(geocoded.get("lon")),
        }

    def _optimize_stops(
        self,
        source_loc: dict[str, Any],
        stops: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        remaining = list(stops)
        ordered: list[dict[str, Any]] = []
        current = source_loc

        while remaining:
            nearest = min(
                remaining,
                key=lambda item: self._distance(
                    current["lat"],
                    current["lon"],
                    item["lat"],
                    item["lon"],
                ),
            )
            ordered.append(nearest)
            current = nearest
            remaining.remove(nearest)

        return ordered

    def _append_unique_order(
        self,
        target: list[list[dict[str, Any]]],
        candidate: list[dict[str, Any]],
    ) -> None:
        signature = self._order_signature(candidate)
        existing = {self._order_signature(item) for item in target}
        if signature not in existing:
            target.append(list(candidate))

    def _order_signature(self, items: list[dict[str, Any]]) -> str:
        return "|".join(
            f"{round(item['lat'],4)},{round(item['lon'],4)}"
            for item in items
        )

    def _distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        radius = 6371000.0
        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        d_phi = math.radians(lat2 - lat1)
        d_lambda = math.radians(lon2 - lon1)

        a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
        return 2 * radius * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    def _get_real_traffic_info(self) -> tuple[float, str, str]:
        state = get_traffic_state()
        ratio = state.get("city_traffic_ratio", 1.0)
        label = state.get("label", "unknown")
        color_map = {
            "free": "#43A047",
            "light": "#66BB6A",
            "moderate": "#FBC02D",
            "heavy": "#E53935",
            "severe": "#B71C1C",
            "unknown": "#78909C",
        }
        return ratio, label, color_map.get(label, "#78909C")
