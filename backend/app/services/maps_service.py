from __future__ import annotations

import time
from urllib.parse import quote_plus

import httpx

from app.core.config import get_settings
from app.models.schemas import LatLng


class MapsService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.base_url = "https://api.maptiler.com/geocoding"
        self._geocode_cache_ttl_seconds = 600
        self._geocode_cache: dict[str, tuple[float, list[dict]]] = {}

    @property
    def api_key(self) -> str:
        return self.settings.maptiler_key

    async def geocode(self, query: str) -> list[dict]:
        cache_key = query.strip().lower()
        now = time.time()
        cached = self._geocode_cache.get(cache_key)
        if cached and cached[0] > now:
            return cached[1]

        url = (
            f"{self.base_url}/{quote_plus(query)}.json"
            f"?autocomplete=true&country=in&language=en&limit=8&key={self.api_key}"
        )
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url)
            response.raise_for_status()
            data = response.json()

        results = []
        for item in data.get("features", []):
            coords = (item.get("geometry", {}) or {}).get("coordinates", [None, None])
            place_id = item.get("id", "")
            results.append(
                {
                    "formatted_address": item.get("place_name", ""),
                    "place_id": place_id,
                    "lat": coords[1],
                    "lng": coords[0],
                }
            )
        self._geocode_cache[cache_key] = (now + self._geocode_cache_ttl_seconds, results)
        return results

    async def geocode_one(self, query: str) -> dict | None:
        results = await self.geocode(query)
        return results[0] if results else None

    async def reverse_geocode(self, lat: float, lng: float) -> dict:
        url = (
            f"{self.base_url}/{lng},{lat}.json"
            f"?language=en&key={self.api_key}"
        )
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url)
            response.raise_for_status()
            data = response.json()

        result = (data.get("features") or [{}])[0]
        return {
            "formatted_address": result.get("place_name", "Unknown location"),
            "place_id": result.get("id", ""),
            "location": LatLng(lat=lat, lng=lng).model_dump(),
        }

    async def place_autocomplete(self, query: str) -> list[dict]:
        url = (
            f"{self.base_url}/{quote_plus(query)}.json"
            f"?autocomplete=true&country=in&language=en&limit=8&key={self.api_key}"
        )
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url)
            response.raise_for_status()
            data = response.json()

        return [
            {
                "description": p.get("place_name", ""),
                "place_id": p.get("id", ""),
            }
            for p in data.get("features", [])
        ]
