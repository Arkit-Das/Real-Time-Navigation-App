import os
import threading

from app.utils.logger import get_logger

logger = get_logger(__name__)

_warm_graphs: dict = {}
_warm_lock = threading.Lock()
_active_warm_key: str | None = None

DEFAULT_FALLBACK_CITY_KEY = "jalgaon_maharashtra_india"


def _normalize_city_key(city_name: str) -> str:
    return city_name.lower().replace(" ", "_").replace(",", "")


def _set_active_key(key: str) -> None:
    global _active_warm_key
    _active_warm_key = key


def warm_graph_for_city(city_name: str) -> None:
    def _load() -> None:
        try:
            from graph.graph_loader import GraphLoader

            loader = GraphLoader()
            graph = loader.load_for_city(city_name, network_type="drive")
            key = _normalize_city_key(city_name)
            with _warm_lock:
                _warm_graphs[key] = graph
                _set_active_key(key)
            logger.info(
                "✓ Graph pre-warmed: {city} | nodes={nodes} | edges={edges}".format(
                    city=city_name,
                    nodes=graph.number_of_nodes(),
                    edges=graph.number_of_edges(),
                )
            )
        except Exception as exc:
            logger.error(f"Graph pre-warm failed for {city_name}: {exc}")

    thread = threading.Thread(target=_load, daemon=True, name=f"GraphWarm-{city_name}")
    thread.start()


def get_warm_graph(city_name: str | None = None):
    """
    Return a pre-loaded road graph.

    If city_name is given, look up that key (legacy / explicit).
    Otherwise prefer the graph last warmed for the device location, then the
    default Jalgaon bootstrap graph if present.
    """
    with _warm_lock:
        if city_name:
            return _warm_graphs.get(_normalize_city_key(city_name))
        if _active_warm_key and _active_warm_key in _warm_graphs:
            return _warm_graphs[_active_warm_key]
        return _warm_graphs.get(DEFAULT_FALLBACK_CITY_KEY)


def blocking_warm_graph(city_name: str):
    """
    Load the city graph synchronously and register it for get_warm_graph.

    Use before latency-sensitive routing (benchmarks, SLA tests) so the first
    /route/plan or assistant call does not pay OSM download / parse on cold start.
    """
    from graph.graph_loader import GraphLoader

    loader = GraphLoader()
    graph = loader.load_for_city(city_name, network_type="drive")
    key = _normalize_city_key(city_name)
    with _warm_lock:
        _warm_graphs[key] = graph
        _set_active_key(key)
    logger.info(
        "Graph warm (blocking): {city} | nodes={nodes} | edges={edges}".format(
            city=city_name,
            nodes=graph.number_of_nodes(),
            edges=graph.number_of_edges(),
        )
    )
    return graph


def warm_graph_for_device_location(
    lat: float,
    lon: float,
    *,
    background: bool = True,
) -> dict | None:
    """
    Load and cache the road graph for the user's current area.

    - Tries Nominatim-derived ``City, State, Country`` for graph_from_place (full
      city network, disk-cached by GraphLoader).
    - Falls back to ``load_for_area`` around (lat, lon) if no place string (also
      disk-cached).

    Updates the active warm graph used by routing when ``get_warm_graph()`` is
    called without arguments.

    Args:
        lat: Device latitude
        lon: Device longitude
        background: If True, run in a daemon thread (default for mobile).

    Returns:
        Stats dict when background=False; None when scheduled asynchronously.
    """

    def _work() -> dict:
        from graph.graph_loader import GraphLoader

        from app.services.geocoding_service import GeocodingService

        loader = GraphLoader()
        geo = GeocodingService()
        place_query = geo.place_query_for_road_graph(lat, lon)
        radius_m = int(os.getenv("DEVICE_GRAPH_WARM_RADIUS_M", "7500"))

        if place_query:
            graph = loader.load_for_city(place_query, network_type="drive")
            key = _normalize_city_key(place_query)
            mode = "city"
        else:
            graph = loader.load_for_area(lat, lon, radius_m=radius_m)
            key = f"area_{round(lat, 4)}_{round(lon, 4)}".replace(".", "d").replace("-", "m")
            mode = "area"

        with _warm_lock:
            _warm_graphs[key] = graph
            _set_active_key(key)

        info = {
            "status": "ok",
            "mode": mode,
            "cache_key": key,
            "place_query": place_query,
            "nodes": graph.number_of_nodes(),
            "edges": graph.number_of_edges(),
        }
        logger.info(
            "Device graph warm ({mode}): key={key} | nodes={nodes} | edges={edges}".format(
                mode=mode,
                key=key,
                nodes=info["nodes"],
                edges=info["edges"],
            )
        )
        return info

    if background:

        def _run() -> None:
            try:
                _work()
            except Exception as exc:
                logger.error(f"Device graph warm failed: {exc}")

        threading.Thread(
            target=_run,
            daemon=True,
            name="GraphWarm-Device",
        ).start()
        return None

    try:
        return _work()
    except Exception as exc:
        logger.error(f"Device graph warm failed: {exc}")
        raise
