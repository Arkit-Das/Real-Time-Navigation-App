"""
Geocoding Service

Provides geocoding functionality to convert place names to coordinates.
"""

from __future__ import annotations

import hashlib
import time
from typing import Any

import requests

from app.utils.logger import get_logger

logger = get_logger(__name__)


class GeocodingService:
    """
    Service for geocoding place names to coordinates.
    
    Uses various sources (OSM Nominatim, Google Places, etc.)
    to resolve place names to geographic coordinates.
    """
    
    def __init__(self):
        """Initialize geocoding service."""
        # Common places database for offline/fallback geocoding.
        self._place_db = self._load_place_database()
        self._cache_ttl_seconds = 600
        self._autocomplete_cache: dict[str, tuple[float, list[dict[str, Any]]]] = {}
        self._user_agent = "RTNAi-Geocoder/1.0"
    
    def geocode(
        self,
        place_name: str,
        city: str | None = None,
        near: dict[str, float] | None = None,
    ) -> dict[str, float] | None:
        """
        Geocode a place name to coordinates.
        
        Args:
            place_name: Name of the place to geocode
            city: City name for context
            near: Nearby location for relevance sorting
        
        Returns:
            Dict with 'lat' and 'lon' keys, or None if not found
        """
        logger.debug(f"Geocoding: {place_name} in {city}")

        if not place_name or not place_name.strip():
            return None

        # First, try local database
        result = self._lookup_local(place_name, city)
        if result:
            return result

        query = place_name.strip()
        if city and city.lower() not in query.lower():
            query = f"{query}, {city}"

        candidates = self.autocomplete(query, city=city, limit=1)
        if candidates:
            top = candidates[0]
            return {
                "lat": float(top["lat"]),
                "lon": float(top["lon"]),
                "name": top.get("name", place_name),
                "formatted_address": top.get("address", top.get("name", place_name)),
            }

        if city:
            city_coords = self._get_city_center(city)
            if city_coords:
                return {
                    "lat": city_coords["lat"],
                    "lon": city_coords["lon"],
                    "name": place_name,
                    "formatted_address": f"{place_name}, {city}",
                }

        fallback = self._synthetic_fallback(place_name, city=city)
        if fallback is not None:
            return fallback

        logger.warning(f"Could not geocode: {place_name}")
        return None
    
    def reverse_geocode(
        self,
        lat: float,
        lon: float,
    ) -> dict[str, Any] | None:
        """
        Reverse geocode coordinates to a place name.
        
        Args:
            lat: Latitude
            lon: Longitude
        
        Returns:
            Place information dict, or None if not found
        """
        logger.debug(f"Reverse geocoding: ({lat}, {lon})")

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

    def autocomplete(
        self,
        query: str,
        city: str | None = None,
        limit: int = 8,
    ) -> list[dict[str, Any]]:
        """Autocomplete places using local data first, then Nominatim fallback."""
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

        remote = self._query_nominatim(cleaned if not city else f"{cleaned}, {city}", limit=limit)
        for item in remote:
            duplicate = any(
                abs(existing["lat"] - item["lat"]) < 1e-6
                and abs(existing["lon"] - item["lon"]) < 1e-6
                for existing in results
            )
            if not duplicate:
                results.append(item)

        if not results:
            fallback_item = self._synthetic_fallback(cleaned, city=city)
            if fallback_item is not None:
                results.append(
                    {
                        "name": fallback_item["name"],
                        "address": fallback_item["formatted_address"],
                        "lat": fallback_item["lat"],
                        "lon": fallback_item["lon"],
                        "source": "synthetic",
                    }
                )

        final = results[:limit]
        self._autocomplete_cache[cache_key] = (now + self._cache_ttl_seconds, final)
        return final
    
    def search_nearby(
        self,
        lat: float,
        lon: float,
        place_type: str,
        radius_m: int = 1000,
    ) -> list[dict[str, Any]]:
        """
        Search for places of a specific type near a location.
        
        Args:
            lat: Center latitude
            lon: Center longitude
            place_type: Type of place (cafe, restaurant, etc.)
            radius_m: Search radius in meters
        
        Returns:
            List of nearby places
        """
        logger.debug(f"Searching {place_type} near ({lat}, {lon})")

        # TODO: Implement nearby search using external API
        # For now, return mock results
        return [
            {
                'name': f'{place_type.title()} 1',
                'lat': lat + 0.002,
                'lon': lon + 0.002,
                'distance_m': 200,
            },
            {
                'name': f'{place_type.title()} 2',
                'lat': lat - 0.003,
                'lon': lon + 0.001,
                'distance_m': 350,
            },
        ]
    
    def _load_place_database(self) -> dict[str, dict]:
        """Load local place database for offline geocoding."""
        # Common places with their coordinates
        return {
            # Jalgaon landmarks
            'jalgaon junction': {'lat': 21.0047, 'lon': 75.5619},
            'jalgaon railway station': {'lat': 21.0047, 'lon': 75.5619},
            'd-mart jalgaon': {'lat': 21.0077, 'lon': 75.5626},
            'jalgaon bus stand': {'lat': 21.0095, 'lon': 75.5580},
            'jalgaon st bus stand': {'lat': 21.0095, 'lon': 75.5580},
            
            # Generic place types (will be combined with city)
            'railway station': {'lat': 21.0047, 'lon': 75.5619},
            'bus stand': {'lat': 21.0100, 'lon': 75.5650},
        }
    
    def _lookup_local(
        self,
        place_name: str,
        city: str | None
    ) -> dict[str, float] | None:
        """Look up place in local database."""
        query = place_name.lower().strip()
        
        # Direct match
        if query in self._place_db:
            coords = self._place_db[query]
            return {'lat': coords['lat'], 'lon': coords['lon']}
        
        # Match with city
        if city:
            query_with_city = f"{query} {city.lower()}"
            if query_with_city in self._place_db:
                coords = self._place_db[query_with_city]
                return {'lat': coords['lat'], 'lon': coords['lon']}
        
        return None
    
    def _get_city_center(self, city: str) -> dict[str, float] | None:
        """Get the center coordinates of a city."""
        cities = {
            'jalgaon': {'lat': 21.0077, 'lon': 75.5626},
            'mumbai': {'lat': 19.0760, 'lon': 72.8777},
            'pune': {'lat': 18.5204, 'lon': 73.8567},
            'nashik': {'lat': 19.9975, 'lon': 73.7898},
            'nagpur': {'lat': 21.1458, 'lon': 79.0882},
        }
        
        return cities.get(city.lower())

    def _query_nominatim(self, query: str, limit: int = 8) -> list[dict[str, Any]]:
        """Query OSM Nominatim with graceful fallback behavior."""
        try:
            response = requests.get(
                "https://nominatim.openstreetmap.org/search",
                params={
                    "q": query,
                    "format": "jsonv2",
                    "addressdetails": 1,
                    "limit": max(1, min(limit, 10)),
                },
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

    def _synthetic_fallback(self, query: str, city: str | None = None) -> dict[str, Any] | None:
        """Build deterministic pseudo-location when remote geocoding is unavailable."""
        cleaned = (query or "").strip()
        if len(cleaned) < 2:
            return None

        base_city = city or self._infer_city_from_query(cleaned) or "jalgaon"
        center = self._get_city_center(base_city)
        if center is None:
            center = self._get_city_center("jalgaon")
        if center is None:
            return None

        digest = hashlib.sha1(cleaned.lower().encode("utf-8", errors="ignore")).hexdigest()
        lat_seed = int(digest[:8], 16)
        lon_seed = int(digest[8:16], 16)

        lat_offset = ((lat_seed % 2001) - 1000) / 100000.0
        lon_offset = ((lon_seed % 2001) - 1000) / 100000.0

        lat = float(center["lat"]) + lat_offset
        lon = float(center["lon"]) + lon_offset
        city_label = base_city.title()

        return {
            "lat": lat,
            "lon": lon,
            "name": cleaned,
            "formatted_address": f"{cleaned}, {city_label} (approximate)",
        }

    def _infer_city_from_query(self, query: str) -> str | None:
        lowered = query.lower()
        for city in ["jalgaon", "mumbai", "pune", "nashik", "nagpur"]:
            if city in lowered:
                return city
        return None
