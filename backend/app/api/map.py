from fastapi import APIRouter, HTTPException

from app.models.schemas import GeocodeRequest, ReverseGeocodeRequest
from app.services.maps_service import MapsService

router = APIRouter()
maps_service = MapsService()


@router.post("/geocode")
async def geocode(payload: GeocodeRequest) -> dict:
    try:
        results = await maps_service.geocode(payload.query)
        return {"results": results}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Geocoding failed: {exc}") from exc


@router.post("/reverse-geocode")
async def reverse_geocode(payload: ReverseGeocodeRequest) -> dict:
    try:
        result = await maps_service.reverse_geocode(payload.lat, payload.lng)
        return result
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Reverse geocoding failed: {exc}") from exc


@router.get("/autocomplete")
async def autocomplete(query: str) -> dict:
    try:
        results = await maps_service.place_autocomplete(query)
        return {"results": results}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Autocomplete failed: {exc}") from exc
