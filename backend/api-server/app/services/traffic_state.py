import threading
from datetime import datetime

_lock = threading.Lock()
_state = {
    "city_traffic_ratio": 1.0,
    "last_updated": None,
    "label": "unknown",
    "reference_ratios": [],
}


def get_traffic_state() -> dict:
    with _lock:
        return dict(_state)


def update_traffic_state(ratios: list[float]) -> None:
    with _lock:
        avg = sum(ratios) / len(ratios) if ratios else 1.0
        _state["city_traffic_ratio"] = round(avg, 3)
        _state["last_updated"] = datetime.utcnow().isoformat() + "Z"
        _state["reference_ratios"] = ratios
        if avg < 1.1:
            _state["label"] = "free"
        elif avg < 1.3:
            _state["label"] = "light"
        elif avg < 1.6:
            _state["label"] = "moderate"
        elif avg < 2.0:
            _state["label"] = "heavy"
        else:
            _state["label"] = "severe"
