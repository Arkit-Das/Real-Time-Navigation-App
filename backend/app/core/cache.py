import time
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


class TTLCache:
    def __init__(self, ttl_seconds: int = 120) -> None:
        self.ttl_seconds = ttl_seconds
        self._store: dict[str, tuple[float, object]] = {}

    def get_or_set(self, key: str, producer: Callable[[], T]) -> T:
        now = time.time()
        if key in self._store:
            expires_at, value = self._store[key]
            if expires_at > now:
                return value  # type: ignore[return-value]

        value = producer()
        self._store[key] = (now + self.ttl_seconds, value)
        return value

    def clear(self) -> None:
        self._store.clear()
