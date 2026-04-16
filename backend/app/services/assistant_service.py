from __future__ import annotations

import re

from app.models.schemas import (
    AssistantConstraints,
    AssistantPlanResponse,
    AssistantUiAction,
    AssistantWaypoint,
    RoutePlanResponse,
)
from app.services.places_service import PlacesService
from app.services.routing_service import RoutingService


class AssistantService:
    def __init__(self) -> None:
        self.routing_service = RoutingService()
        self.places_service = PlacesService()

    async def build_plan(self, user_input: str, source: str) -> AssistantPlanResponse:
        intent = await self._parse_intent(user_input)

        origin = intent["origin"]
        destination = intent["destination"]
        constraints = intent["constraints"]
        explicit_waypoints: list[dict[str, str]] = intent["explicit_waypoints"]
        inferred_waypoints: list[dict[str, str]] = intent["inferred_waypoints"]

        resolved_origin = source if origin == "current_location" else origin
        route = await self.routing_service.route_by_locations(
            source=resolved_origin,
            destination=destination,
            stops=[w["name"] for w in explicit_waypoints],
            optimize=True,
            alternatives=True,
        )

        # Resolve inferred utility stops against corridor when possible.
        resolved_inferred: list[dict[str, str]] = []
        for inferred in inferred_waypoints:
            stop_name = inferred["name"]
            if route.options:
                place_type = self._task_to_place_type(inferred["type"])
                if place_type:
                    places = await self.places_service.find_near_route(
                        [p.model_dump() for p in route.options[0].points],
                        place_type=place_type,
                    )
                    if places:
                        best = places[0]
                        candidate = f"{best['name']}, {best.get('vicinity', '')}".strip(", ")
                        if self._normalize_name(candidate) not in {"", "unknown", "unknown,", "unknown location"}:
                            stop_name = candidate
            resolved_inferred.append({"name": stop_name, "type": inferred["type"]})

        combined_waypoints = self._dedupe_waypoints(explicit_waypoints + resolved_inferred)

        optimized_route = await self.routing_service.route_by_locations(
            source=resolved_origin,
            destination=destination,
            stops=[w["name"] for w in combined_waypoints],
            optimize=True,
            alternatives=True,
        )

        if constraints.avoid_traffic and optimized_route.options:
            optimized_route = RoutePlanResponse(
                ordered_stops=optimized_route.ordered_stops,
                options=sorted(optimized_route.options, key=lambda opt: opt.traffic_ratio),
            )

        ordered_names = optimized_route.ordered_stops or [w["name"] for w in combined_waypoints]
        typed_lookup = {self._normalize_name(w["name"]): w["type"] for w in combined_waypoints}
        waypoints = [
            AssistantWaypoint(
                name=name,
                type=typed_lookup.get(self._normalize_name(name), "custom"),
                priority=index + 1,
            )
            for index, name in enumerate(ordered_names)
        ]

        intent_summary = self._build_summary(origin, destination, waypoints, constraints)
        final_route_order = [origin, *[w.name for w in waypoints], destination]

        return AssistantPlanResponse(
            intent_summary=intent_summary,
            origin=origin,
            destination=destination,
            waypoints=waypoints,
            constraints=constraints,
            final_route_order=final_route_order,
            assistant_notes="All explicit and inferred voice-command stops are included and stop-optimized.",
            ui_action=AssistantUiAction(),
        )

    async def _parse_intent(self, user_input: str) -> dict:
        return self._fallback_parse(user_input)

    def _fallback_parse(self, user_input: str) -> dict:
        lower = user_input.lower()
        origin = self._extract_origin(user_input) or "current_location"
        destination = self._extract_destination(user_input) or "destination"

        explicit_waypoints = self._extract_explicit_waypoints(user_input)
        explicit_waypoints = [w for w in explicit_waypoints if self._normalize_name(w["name"]) != self._normalize_name(destination)]

        inferred_waypoints: list[dict[str, str]] = []
        if any(token in lower for token in ["fuel", "petrol", "diesel"]):
            inferred_waypoints.append({"name": "Fuel stop", "type": "fuel"})
        if any(token in lower for token in ["food", "restaurant", "eat", "meal"]):
            inferred_waypoints.append({"name": "Food stop", "type": "restaurant"})
        if any(token in lower for token in ["medicine", "pharmacy", "medical"]):
            inferred_waypoints.append({"name": "Medicine stop", "type": "pharmacy"})

        constraints = AssistantConstraints(
            avoid_traffic=("avoid traffic" in lower or "less traffic" in lower),
            avoid_toll=("avoid toll" in lower or "no toll" in lower),
            avoid_construction=("avoid construction" in lower or "construction" in lower),
            fastest_route=True,
        )

        return {
            "origin": origin,
            "destination": destination,
            "explicit_waypoints": explicit_waypoints,
            "inferred_waypoints": inferred_waypoints,
            "constraints": constraints,
        }

    def _extract_origin(self, user_input: str) -> str | None:
        match = re.search(r"\bfrom\s+(.+?)\s+to\s+", user_input, flags=re.IGNORECASE)
        if not match:
            return None
        return self._clean_location(match.group(1))

    def _extract_destination(self, user_input: str) -> str | None:
        match = re.search(r"\bto\s+(.+)", user_input, flags=re.IGNORECASE)
        if not match:
            return None
        tail = match.group(1)
        splitters = [
            r"\bvia\b",
            r"\bthrough\b",
            r"\bstop\s+at\b",
            r"\bavoid\b",
            r"\bavoiding\b",
            r"\bwith\b",
            r"\bplease\b",
            r"\bpick\s+up\b",
        ]
        part = re.split("|".join(splitters), tail, maxsplit=1, flags=re.IGNORECASE)[0]
        cleaned = self._clean_location(part)
        if cleaned:
            return cleaned
        return None

    def _extract_explicit_waypoints(self, user_input: str) -> list[dict[str, str]]:
        waypoints: list[dict[str, str]] = []
        patterns = [r"\bvia\s+(.+)", r"\bthrough\s+(.+)", r"\bstop\s+at\s+(.+)"]

        for pattern in patterns:
            match = re.search(pattern, user_input, flags=re.IGNORECASE)
            if not match:
                continue
            segment = re.split(
                r"\b(?:avoid|avoiding|with|please|pick\s+up)\b",
                match.group(1),
                maxsplit=1,
                flags=re.IGNORECASE,
            )[0]
            for token in re.split(r",|\band\b", segment, flags=re.IGNORECASE):
                cleaned = self._clean_location(token)
                if not cleaned:
                    continue
                if any(word in cleaned.lower() for word in ["fuel", "food", "restaurant", "medicine", "pharmacy"]):
                    continue
                waypoints.append({"name": cleaned, "type": "custom"})

        return self._dedupe_waypoints(waypoints)

    def _task_to_place_type(self, task_type: str) -> str | None:
        if task_type == "pharmacy":
            return "pharmacy"
        if task_type == "fuel":
            return "gas_station"
        if task_type == "restaurant":
            return "restaurant"
        return None

    def _clean_location(self, value: str) -> str:
        cleaned = re.sub(r"\s+", " ", value).strip(" ,.!?")
        cleaned = re.sub(
            r"\b(?:pick\s+up|for|a|an|the)\b",
            "",
            cleaned,
            flags=re.IGNORECASE,
        )
        return re.sub(r"\s+", " ", cleaned).strip(" ,.!?")

    def _normalize_name(self, value: str) -> str:
        return re.sub(r"\s+", " ", value).strip().lower()

    def _dedupe_waypoints(self, items: list[dict[str, str]]) -> list[dict[str, str]]:
        seen: set[str] = set()
        result: list[dict[str, str]] = []
        for item in items:
            key = self._normalize_name(item["name"])
            if not key or key in seen:
                continue
            seen.add(key)
            result.append(item)
        return result

    def _build_summary(
        self,
        origin: str,
        destination: str,
        waypoints: list[AssistantWaypoint],
        constraints: AssistantConstraints,
    ) -> str:
        stop_text = "none" if not waypoints else ", ".join(w.name for w in waypoints)
        flags = []
        if constraints.avoid_traffic:
            flags.append("avoid traffic")
        if constraints.avoid_toll:
            flags.append("avoid tolls")
        if constraints.avoid_construction:
            flags.append("avoid construction")
        constraint_text = "no extra constraints" if not flags else ", ".join(flags)
        return f"Route from {origin} to {destination} with stops: {stop_text}; constraints: {constraint_text}."
