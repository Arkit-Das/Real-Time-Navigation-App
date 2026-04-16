from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.utils.logger import get_logger

logger = get_logger(__name__)


class MobileSavedLocationsService:
    """Lightweight file-backed storage for Flutter saved locations."""

    def __init__(self, store_path: Path | None = None) -> None:
        app_root = Path(__file__).resolve().parents[1]
        self._store_path = store_path or (app_root / ".runtime" / "saved_locations.json")
        self._lock = threading.Lock()

        self._store_path.parent.mkdir(parents=True, exist_ok=True)
        if not self._store_path.exists():
            self._write_records([])

    def list_all(self) -> list[dict[str, Any]]:
        with self._lock:
            records = self._read_records()
        records.sort(key=lambda item: item.get("created_at", ""), reverse=True)
        return records

    def create(self, name: str, lat: float, lng: float, category: str) -> dict[str, Any]:
        with self._lock:
            records = self._read_records()
            record = {
                "id": uuid.uuid4().hex,
                "name": name,
                "lat": float(lat),
                "lng": float(lng),
                "category": category,
                "created_at": self._timestamp(),
            }
            records.append(record)
            self._write_records(records)
            return record

    def update_category(self, location_id: str, category: str) -> dict[str, Any] | None:
        with self._lock:
            records = self._read_records()
            for item in records:
                if item.get("id") == location_id:
                    item["category"] = category
                    self._write_records(records)
                    return item
        return None

    def delete(self, location_id: str) -> bool:
        with self._lock:
            records = self._read_records()
            filtered = [item for item in records if item.get("id") != location_id]
            if len(filtered) == len(records):
                return False
            self._write_records(filtered)
            return True

    def _read_records(self) -> list[dict[str, Any]]:
        try:
            data = json.loads(self._store_path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return [item for item in data if isinstance(item, dict)]
        except Exception as exc:
            logger.warning(f"Failed to read saved locations store: {exc}")
        return []

    def _write_records(self, records: list[dict[str, Any]]) -> None:
        payload = json.dumps(records, ensure_ascii=True, indent=2)
        self._store_path.write_text(payload, encoding="utf-8")

    def _timestamp(self) -> str:
        return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
