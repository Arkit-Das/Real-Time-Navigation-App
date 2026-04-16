from fastapi import APIRouter, HTTPException

from app.models.schemas import (
    SavedLocationCreateRequest,
    SavedLocationResponse,
    SavedLocationUpdateRequest,
)
from app.services.saved_locations_service import SavedLocationsService

router = APIRouter()
saved_locations_service = SavedLocationsService()


@router.get("", response_model=list[SavedLocationResponse])
async def list_saved_locations() -> list[SavedLocationResponse]:
    try:
        rows = await saved_locations_service.list_all()
        return [SavedLocationResponse(**row) for row in rows]
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to fetch saved locations: {exc}") from exc


@router.post("", response_model=SavedLocationResponse)
async def create_saved_location(payload: SavedLocationCreateRequest) -> SavedLocationResponse:
    try:
        row = await saved_locations_service.create(
            name=payload.name,
            lat=payload.lat,
            lng=payload.lng,
            category=payload.category,
        )
        return SavedLocationResponse(**row)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to save location: {exc}") from exc


@router.patch("/{location_id}", response_model=SavedLocationResponse)
async def update_saved_location_category(
    location_id: str,
    payload: SavedLocationUpdateRequest,
) -> SavedLocationResponse:
    try:
        row = await saved_locations_service.update_category(location_id, payload.category)
        if row is None:
            raise HTTPException(status_code=404, detail="Saved location not found")
        return SavedLocationResponse(**row)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to update location category: {exc}") from exc


@router.delete("/{location_id}")
async def delete_saved_location(location_id: str) -> dict[str, bool]:
    try:
        deleted = await saved_locations_service.delete(location_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Saved location not found")
        return {"deleted": True}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to delete location: {exc}") from exc
