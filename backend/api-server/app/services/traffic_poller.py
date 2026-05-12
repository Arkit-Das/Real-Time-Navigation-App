import os
import threading
import time

import requests

from app.services.traffic_state import update_traffic_state
from app.utils.logger import get_logger

logger = get_logger(__name__)
REFRESH_SECONDS = int(os.getenv("TRAFFIC_REFRESH_SECONDS", 1800))


def _poll_once(api_key: str) -> None:
    from app.services.traffic_calibration import JALGAON_REFERENCE_ROUTES

    ratios = []
    for route in JALGAON_REFERENCE_ROUTES:
        try:
            response = requests.get(
                "https://maps.googleapis.com/maps/api/directions/json",
                params={
                    "origin": route["origin"],
                    "destination": route["destination"],
                    "mode": "driving",
                    "departure_time": "now",
                    "traffic_model": "best_guess",
                    "key": api_key,
                },
                timeout=10,
            )
            data = response.json()
            if data.get("status") == "OK":
                leg = data["routes"][0]["legs"][0]
                free_flow = leg["duration"]["value"]
                in_traffic = leg.get("duration_in_traffic", {}).get("value", free_flow)
                ratio = in_traffic / max(free_flow, 1)
                ratios.append(ratio)
                logger.debug(f"Traffic ratio for {route['name']}: {ratio:.2f}")
        except Exception as exc:
            logger.warning(f"Traffic poll failed for {route['name']}: {exc}")

    if ratios:
        update_traffic_state(ratios)
        avg = sum(ratios) / len(ratios)
        logger.info(f"Traffic state updated: avg ratio = {avg:.2f}")


def start_traffic_poller(api_key: str) -> None:
    if not api_key:
        logger.warning(
            "GOOGLE_MAPS_API_KEY not set. "
            "Traffic calibration disabled. "
            "Fluid routing will use time-of-day profiles only (less accurate)."
        )
        return

    def loop() -> None:
        _poll_once(api_key)
        while True:
            time.sleep(REFRESH_SECONDS)
            _poll_once(api_key)

    thread = threading.Thread(target=loop, daemon=True, name="TrafficPoller")
    thread.start()
    logger.info(f"Traffic poller started (refresh every {REFRESH_SECONDS}s)")
