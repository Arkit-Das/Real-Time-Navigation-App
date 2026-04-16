from __future__ import annotations

import datetime as dt
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorClient

from app.core.config import get_settings


class SavedLocationsService:
    def __init__(self) -> None:
        settings = get_settings()
        self._client = AsyncIOMotorClient(settings.mongodb_uri)
        self._collection = self._client[settings.mongodb_database]["saved_locations"]

    async def create(self, name: str, lat: float, lng: float, category: str) -> dict[str, Any]:
        payload = {
            "name": name,
            "lat": lat,
            "lng": lng,
            "category": category,
            "created_at": dt.datetime.utcnow().isoformat(),
        }
        result = await self._collection.insert_one(payload)
        payload["_id"] = result.inserted_id
        return self._serialize(payload)

    async def list_all(self) -> list[dict[str, Any]]:
        cursor = self._collection.find().sort("created_at", -1)
        docs = await cursor.to_list(length=200)
        return [self._serialize(doc) for doc in docs]

    async def delete(self, location_id: str) -> bool:
        result = await self._collection.delete_one({"_id": ObjectId(location_id)})
        return result.deleted_count > 0

    async def update_category(self, location_id: str, category: str) -> dict[str, Any] | None:
        await self._collection.update_one(
            {"_id": ObjectId(location_id)},
            {"$set": {"category": category}},
        )
        doc = await self._collection.find_one({"_id": ObjectId(location_id)})
        if not doc:
            return None
        return self._serialize(doc)

    def _serialize(self, doc: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": str(doc.get("_id", "")),
            "name": doc.get("name", ""),
            "lat": float(doc.get("lat", 0.0)),
            "lng": float(doc.get("lng", 0.0)),
            "category": doc.get("category", "Favorite"),
            "created_at": doc.get("created_at", ""),
        }
