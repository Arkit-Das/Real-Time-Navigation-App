from __future__ import annotations


def traffic_ratio_to_level(ratio: float) -> str:
    if ratio >= 1.5:
        return "heavy"
    if ratio >= 1.2:
        return "moderate"
    return "light"


def congestion_color(level: str) -> str:
    if level == "heavy":
        return "#E53935"
    if level == "moderate":
        return "#FBC02D"
    return "#43A047"
