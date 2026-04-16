from __future__ import annotations

import httpx

from app.core.config import get_settings


class PlacesService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.base_url = "https://overpass-api.de/api/interpreter"

    async def find_near_route(
        self,
        points: list[dict],
        place_type: str,
        radius: int = 2500,
    ) -> list[dict]:
        if not points:
            return []

        sampled_points = points[:: max(1, len(points) // 12)]
        found: dict[str, dict] = {}
        tag = self._place_type_to_overpass_tag(place_type)

        async with httpx.AsyncClient(timeout=15.0) as client:
            for point in sampled_points:
                lat = point["lat"]
                lng = point["lng"]
                query = f"""
                [out:json][timeout:20];
                (
                  node[{tag}](around:{radius},{lat},{lng});
                  way[{tag}](around:{radius},{lat},{lng});
                  relation[{tag}](around:{radius},{lat},{lng});
                );
                out center 20;
                """

                try:
                    response = await client.post(self.base_url, data={"data": query})
                    response.raise_for_status()
                except httpx.HTTPError:
                    continue

                for item in response.json().get("elements", [])[:10]:
                    pid = str(item.get("id"))
                    if not pid:
                        continue

                    tags = item.get("tags", {})
                    center = item.get("center", {})
                    place_lat = item.get("lat", center.get("lat"))
                    place_lng = item.get("lon", center.get("lon"))

                    if place_lat is None or place_lng is None:
                        continue

                    found[pid] = {
                        "name": tags.get("name", "Unknown"),
                        "rating": 0.0,
                        "lat": place_lat,
                        "lng": place_lng,
                        "vicinity": tags.get("addr:full", tags.get("addr:street", "")),
                        "types": [place_type],
                    }

        places = list(found.values())
        places.sort(key=lambda p: (p.get("rating", 0.0), p.get("name", "")), reverse=True)
        return places

    def _place_type_to_overpass_tag(self, place_type: str) -> str:
        mapping = {
            "hotel": '"tourism"="hotel"',
            "lodging": '"tourism"="hotel"',
            "resort": '"tourism"="hotel"',
            "guest_house": '"tourism"="guest_house"',
            "pharmacy": '"amenity"="pharmacy"',
            "gas_station": '"amenity"="fuel"',
            "restaurant": '"amenity"="restaurant"',
            "cafe": '"amenity"="cafe"',
            "coffee": '"amenity"="cafe"',
            "mall": '"shop"="mall"',
            "supermarket": '"shop"="supermarket"',
            "hospital": '"amenity"="hospital"',
            "park": '"leisure"="park"',
            "tourist_attraction": '"tourism"="attraction"',
            "atm": '"amenity"="atm"',
            "bank": '"amenity"="bank"',
        }
        return mapping.get(place_type, '"amenity"="restaurant"')
