"""
Geocoding Service

Provides geocoding functionality to convert place names to coordinates.
"""

from __future__ import annotations

import math
import os
import time
from typing import Any

import requests

from app.utils.logger import get_logger

logger = get_logger(__name__)


class GeocodingService:
    """
    Service for geocoding place names to coordinates.

    Uses Google APIs when available with Nominatim as a fallback.
    """

    PLACE_CATEGORIES = {
        "atm",
        "hospital",
        "pharmacy",
        "cafe",
        "coffee",
        "restaurant",
        "food",
        "petrol",
        "fuel",
        "gas station",
        "hotel",
        "police",
        "parking",
        "supermarket",
        "grocery",
        "mall",
        "bank",
        "school",
        "college",
        "bus stop",
        "metro",
        "railway station",
        "train station",
        "railway",
        "temple",
        "mosque",
        "church",
        "park",
        "stadium",
        "cinema",
        "theatre",
        "library",
        "clinic",
        "doctor",
    }

    PLACE_TYPE_GOOGLE_MAP = {
        "atm": ["atm"],
        "hospital": ["hospital", "doctor"],
        "pharmacy": ["pharmacy", "drugstore"],
        "cafe": ["cafe"],
        "coffee": ["cafe"],
        "restaurant": ["restaurant"],
        "food": ["restaurant"],
        "petrol": ["gas_station"],
        "fuel": ["gas_station"],
        "gas station": ["gas_station"],
        "hotel": ["hotel", "lodging"],
        "police": ["police"],
        "parking": ["parking"],
        "supermarket": ["supermarket", "grocery_store"],
        "grocery": ["supermarket"],
        "mall": ["shopping_mall"],
        "bank": ["bank"],
        "school": ["school"],
        "college": ["university"],
        "bus stop": ["bus_stop", "transit_station"],
        "metro": ["transit_station"],
        "railway station": ["train_station", "transit_station"],
        "train station": ["train_station", "transit_station"],
        "railway": ["train_station", "transit_station"],
        "temple": ["hindu_temple"],
        "mosque": ["mosque"],
        "church": ["church"],
        "park": ["park"],
        "stadium": ["stadium"],
        "cinema": ["movie_theater"],
        "theatre": ["movie_theater"],
        "library": ["library"],
        "clinic": ["doctor", "hospital"],
    }

    def __init__(self):
        """Initialize geocoding service."""
        self._google_key = os.getenv("GOOGLE_MAPS_API_KEY", "")
        self._place_db = self._load_place_database()
        self._place_detail_cache: dict[str, dict[str, Any]] = {}
        self._autocomplete_cache: dict[str, tuple[float, list[dict[str, Any]]]] = {}
        self._cache_ttl_seconds = 600
        self._user_agent = "RTNAi-Geocoder/1.0"

    def is_place_category(self, query: str) -> bool:
        return (query or "").lower().strip() in self.PLACE_CATEGORIES

    def geocode(
        self,
        place_name: str,
        city: str | None = None,
        near: dict[str, float] | None = None,
    ) -> dict[str, Any] | None:
        """Geocode a place name to coordinates."""
        logger.debug(f"Geocoding: {place_name} in {city}")

        if not place_name or not place_name.strip():
            return None

        local = self._lookup_local(place_name, city)
        if local:
            return {
                "lat": float(local["lat"]),
                "lon": float(local["lon"]),
                "name": place_name,
                "formatted_address": f"{place_name}, {city}" if city else place_name,
            }

        query = place_name.strip()
        if city and city.lower() not in query.lower():
            query = f"{query}, {city}"

        if self._google_key:
            google = self._google_geocode(query, near=near)
            if google:
                return google

        nominatim = self._query_nominatim(query, limit=1, near=near)
        if not nominatim and near:
            nominatim = self._query_nominatim(query, limit=1, near=None)
        if nominatim:
            top = nominatim[0]
            return {
                "lat": float(top["lat"]),
                "lon": float(top["lon"]),
                "name": top.get("name", place_name),
                "formatted_address": top.get("address", place_name),
            }

        if city:
            city_coords = self._get_city_center(city)
            if city_coords:
                return {
                    "lat": float(city_coords["lat"]),
                    "lon": float(city_coords["lon"]),
                    "name": place_name,
                    "formatted_address": f"{place_name}, {city}",
                }

        logger.warning(f"Could not geocode: {place_name!r} (city={city!r})")
        return None

    def autocomplete(
        self,
        query: str,
        city: str | None = None,
        limit: int = 8,
    ) -> list[dict[str, Any]]:
        cleaned = (query or "").strip()
        if len(cleaned) < 2:
            return []

        cache_key = f"{cleaned.lower()}::{city or ''}::{limit}"
        now = time.time()

        cached = self._autocomplete_cache.get(cache_key)
        if cached and cached[0] > now:
            return cached[1]

        results: list[dict[str, Any]] = []

        local_match = self._lookup_local(cleaned, city)
        if local_match:
            results.append(
                {
                    "name": cleaned,
                    "address": f"{cleaned}, {city}" if city else cleaned,
                    "lat": float(local_match["lat"]),
                    "lon": float(local_match["lon"]),
                    "source": "local",
                }
            )

        if self._google_key:
            google_results = self._google_autocomplete(cleaned, city, limit)
            results.extend(google_results)

        if not results:
            nominatim = self._query_nominatim(cleaned if not city else f"{cleaned}, {city}", limit=limit)
            results.extend(nominatim)

        final = results[:limit]
        self._autocomplete_cache[cache_key] = (now + self._cache_ttl_seconds, final)
        return final

    def _get_place_details(self, place_id: str) -> dict[str, Any] | None:
        if not place_id:
            return None
        cached = self._place_detail_cache.get(place_id)
        if cached:
            return cached
        if not self._google_key:
            return None

        try:
            response = requests.get(
                "https://maps.googleapis.com/maps/api/place/details/json",
                params={
                    "place_id": place_id,
                    "fields": "geometry,name,formatted_address",
                    "key": self._google_key,
                    "language": "en",
                },
                timeout=8,
            )
            data = response.json()
            if data.get("status") != "OK":
                return None
            result = data.get("result", {})
            location = result.get("geometry", {}).get("location", {})
            details = {
                "lat": location.get("lat"),
                "lon": location.get("lng"),
                "name": result.get("name", ""),
                "formatted_address": result.get("formatted_address", ""),
            }
            if details["lat"] is None or details["lon"] is None:
                return None
            self._place_detail_cache[place_id] = details
            return details
        except Exception as exc:
            logger.debug(f"Place details lookup failed: {exc}")
            return None

    def reverse_geocode(self, lat: float, lon: float) -> dict[str, Any] | None:
        logger.debug(f"Reverse geocoding: ({lat}, {lon})")

        if self._google_key:
            try:
                response = requests.get(
                    "https://maps.googleapis.com/maps/api/geocode/json",
                    params={
                        "latlng": f"{lat},{lon}",
                        "key": self._google_key,
                        "language": "en",
                    },
                    timeout=8,
                )
                data = response.json()
                if data.get("status") == "OK":
                    result = data["results"][0]
                    return {
                        "name": result.get("formatted_address", "Location"),
                        "address": result.get("formatted_address", "Location"),
                        "place_id": result.get("place_id", ""),
                    }
            except Exception as exc:
                logger.debug(f"Google reverse geocode failed: {exc}")

        try:
            response = requests.get(
                "https://nominatim.openstreetmap.org/reverse",
                params={
                    "lat": lat,
                    "lon": lon,
                    "format": "jsonv2",
                    "addressdetails": 1,
                },
                headers={"User-Agent": self._user_agent},
                timeout=6,
            )
            if response.ok:
                payload = response.json()
                return {
                    "name": payload.get("name") or "Location",
                    "address": payload.get("display_name") or f"{lat:.5f}, {lon:.5f}",
                    "place_id": str(payload.get("place_id", "")),
                }
        except Exception as exc:
            logger.debug(f"Reverse geocode remote lookup failed: {exc}")

        return {
            "name": "Location",
            "address": f"{lat:.5f}, {lon:.5f}",
            "place_id": "",
        }

    def place_query_for_road_graph(self, lat: float, lon: float) -> str | None:
        """
        Build a place string suitable for OSMnx graph_from_place from coordinates.

        Uses Nominatim reverse address fields (city/town/village + state + country).
        Returns None if the response cannot be turned into a stable place query.
        """
        try:
            response = requests.get(
                "https://nominatim.openstreetmap.org/reverse",
                params={
                    "lat": lat,
                    "lon": lon,
                    "format": "jsonv2",
                    "addressdetails": 1,
                },
                headers={"User-Agent": self._user_agent},
                timeout=6,
            )
            if not response.ok:
                return None
            payload = response.json()
            addr = payload.get("address") or {}
            city = (
                addr.get("city")
                or addr.get("town")
                or addr.get("municipality")
                or addr.get("village")
                or addr.get("county")
            )
            state = addr.get("state")
            country = addr.get("country")
            if city and state:
                tail = ", ".join(p for p in (state, country) if p)
                return f"{city}, {tail}" if tail else f"{city}, {state}"
            if city and country:
                return f"{city}, {country}"
            if state and country:
                return f"{state}, {country}"
        except Exception as exc:
            logger.debug(f"place_query_for_road_graph failed: {exc}")
        return None

    def search_nearby(
        self,
        lat: float,
        lon: float,
        place_type: str,
        radius_m: int = 1000,
    ) -> list[dict[str, Any]]:
        logger.debug(f"Searching {place_type} near ({lat}, {lon})")

        place_key = (place_type or "").lower().strip()
        included_types = self.PLACE_TYPE_GOOGLE_MAP.get(place_key, [place_key])

        if self._google_key and included_types and included_types[0]:
            try:
                response = requests.post(
                    "https://places.googleapis.com/v1/places:searchNearby",
                    headers={
                        "X-Goog-Api-Key": self._google_key,
                        "X-Goog-FieldMask": "places.displayName,places.location,places.formattedAddress,places.rating",
                        "Content-Type": "application/json",
                    },
                    json={
                        "includedTypes": included_types,
                        "maxResultCount": 10,
                        "locationRestriction": {
                            "circle": {
                                "center": {"latitude": float(lat), "longitude": float(lon)},
                                "radius": float(radius_m),
                            }
                        },
                    },
                    timeout=8,
                )
                data = response.json()
                places = data.get("places", [])
                results: list[dict[str, Any]] = []
                for place in places:
                    display = place.get("displayName", {}).get("text") or "Unknown"
                    location = place.get("location", {})
                    plat = location.get("latitude")
                    plon = location.get("longitude")
                    if plat is None or plon is None:
                        continue
                    distance = self._haversine_m(lat, lon, plat, plon)
                    results.append(
                        {
                            "name": display,
                            "lat": float(plat),
                            "lon": float(plon),
                            "distance_m": distance,
                            "address": place.get("formattedAddress", ""),
                            "rating": place.get("rating", None),
                        }
                    )
                results.sort(key=lambda item: item.get("distance_m", 0))
                return results
            except Exception as exc:
                logger.debug(f"Google nearby search failed: {exc}")

        fallback_query = f"{place_type} near {lat},{lon}".strip()
        fallback = self._query_nominatim(fallback_query, limit=10)
        results = []
        for item in fallback:
            distance = self._haversine_m(lat, lon, item["lat"], item["lon"])
            results.append(
                {
                    "name": item.get("name", place_type),
                    "lat": float(item["lat"]),
                    "lon": float(item["lon"]),
                    "distance_m": distance,
                    "address": item.get("address", ""),
                    "rating": None,
                }
            )
        results.sort(key=lambda item: item.get("distance_m", 0))
        return results

    @staticmethod
    def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        r = 6371000
        lat1_r = math.radians(lat1)
        lat2_r = math.radians(lat2)
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = math.sin(dlat / 2) ** 2 + math.cos(lat1_r) * math.cos(lat2_r) * math.sin(dlon / 2) ** 2
        return r * 2 * math.asin(math.sqrt(a))

    def _google_geocode(
        self, query: str, near: dict[str, float] | None = None
    ) -> dict[str, Any] | None:
        try:
            params: dict[str, Any] = {
                "address": query,
                "key": self._google_key,
                "region": "in",
                "language": "en",
            }
            if near and near.get("lat") is not None and near.get("lon") is not None:
                lat = float(near["lat"])
                lon = float(near["lon"])
                d = 0.06
                params["bounds"] = f"{lat - d},{lon - d}|{lat + d},{lon + d}"
            response = requests.get(
                "https://maps.googleapis.com/maps/api/geocode/json",
                params=params,
                timeout=8,
            )
            data = response.json()
            if data.get("status") != "OK":
                return None
            result = data["results"][0]
            location = result["geometry"]["location"]
            return {
                "lat": float(location["lat"]),
                "lon": float(location["lng"]),
                "name": result.get("formatted_address", query),
                "formatted_address": result.get("formatted_address", query),
                "place_id": result.get("place_id", ""),
            }
        except Exception as exc:
            logger.debug(f"Google geocode failed: {exc}")
            return None

    def _google_autocomplete(
        self,
        query: str,
        city: str | None,
        limit: int,
    ) -> list[dict[str, Any]]:
        try:
            response = requests.get(
                "https://maps.googleapis.com/maps/api/place/autocomplete/json",
                params={
                    "input": query,
                    "key": self._google_key,
                    "components": "country:in",
                    "language": "en",
                    "types": "geocode|establishment",
                },
                timeout=8,
            )
            data = response.json()
            if data.get("status") != "OK":
                return []
            results: list[dict[str, Any]] = []
            for prediction in data.get("predictions", [])[:limit]:
                place_id = prediction.get("place_id", "")
                details = self._get_place_details(place_id)
                if not details:
                    continue
                results.append(
                    {
                        "name": details.get("name") or prediction.get("description", ""),
                        "address": details.get("formatted_address") or prediction.get("description", ""),
                        "lat": float(details["lat"]),
                        "lon": float(details["lon"]),
                        "source": "google",
                        "place_id": place_id,
                    }
                )
            return results
        except Exception as exc:
            logger.debug(f"Google autocomplete failed: {exc}")
            return []

    def _load_place_database(self) -> dict[str, dict]:
        """Load local place database for offline geocoding."""
        return {
            "jalgaon junction": {"lat": 21.0047, "lon": 75.5619},
            "jalgaon railway station": {"lat": 21.0047, "lon": 75.5619},
            "d-mart jalgaon": {"lat": 21.0077, "lon": 75.5626},
            "jalgaon bus stand": {"lat": 21.0095, "lon": 75.5580},
            "jalgaon st bus stand": {"lat": 21.0095, "lon": 75.5580},
        }

    def _lookup_local(self, place_name: str, city: str | None) -> dict[str, float] | None:
        query = place_name.lower().strip()

        if query in self._place_db:
            coords = self._place_db[query]
            return {"lat": coords["lat"], "lon": coords["lon"]}

        if city:
            query_with_city = f"{query} {city.lower()}"
            if query_with_city in self._place_db:
                coords = self._place_db[query_with_city]
                return {"lat": coords["lat"], "lon": coords["lon"]}

        return None

    def _get_city_center(self, city: str) -> dict[str, float] | None:
        cities = {
            "jalgaon": {"lat": 21.0077, "lon": 75.5626},
            "mumbai": {"lat": 19.0760, "lon": 72.8777},
            "pune": {"lat": 18.5204, "lon": 73.8567},
            "nashik": {"lat": 19.9975, "lon": 73.7898},
            "nagpur": {"lat": 21.1458, "lon": 79.0882},
        }

        return cities.get(city.lower())

    def _query_nominatim(
        self,
        query: str,
        limit: int = 8,
        near: dict[str, float] | None = None,
    ) -> list[dict[str, Any]]:
        try:
            params: dict[str, Any] = {
                "q": query,
                "format": "jsonv2",
                "addressdetails": 1,
                "limit": max(1, min(limit, 10)),
            }
            if near and near.get("lat") is not None and near.get("lon") is not None:
                lat = float(near["lat"])
                lon = float(near["lon"])
                delta = 0.1
                params["viewbox"] = f"{lon - delta},{lat + delta},{lon + delta},{lat - delta}"
                params["bounded"] = 1

            response = requests.get(
                "https://nominatim.openstreetmap.org/search",
                params=params,
                headers={"User-Agent": self._user_agent},
                timeout=6,
            )
            if not response.ok:
                return []

            payload = response.json()
            results: list[dict[str, Any]] = []
            for item in payload:
                try:
                    results.append(
                        {
                            "name": item.get("name") or item.get("display_name", "Unknown"),
                            "address": item.get("display_name", "Unknown"),
                            "lat": float(item["lat"]),
                            "lon": float(item["lon"]),
                            "source": "nominatim",
                        }
                    )
                except (KeyError, TypeError, ValueError):
                    continue

            return results
        except Exception as exc:
            logger.debug(f"Nominatim lookup failed: {exc}")
            return []
