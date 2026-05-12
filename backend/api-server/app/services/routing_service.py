"""
Routing Service

Provides routing functionality using the routing engine.
"""

from typing import Any
import math
import os
import time
from datetime import datetime

from app.utils.logger import get_logger
from app.runtime_control import get_runtime_tuning

logger = get_logger(__name__)

_route_cache: dict = {}
_ROUTE_CACHE_TTL = 300


def _cache_key(slat: float, slon: float, elat: float, elon: float, hour: int) -> str:
    return f"{round(slat,4)},{round(slon,4)}-{round(elat,4)},{round(elon,4)}-h{hour}"


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000
    lat1_r, lon1_r = math.radians(lat1), math.radians(lon1)
    lat2_r, lon2_r = math.radians(lat2), math.radians(lon2)
    dlat = lat2_r - lat1_r
    dlon = lon2_r - lon1_r
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1_r) * math.cos(lat2_r) * math.sin(dlon / 2) ** 2
    return r * 2 * math.asin(math.sqrt(a))


class RoutingService:
    """
    Service for computing navigation routes.
    
    Interfaces with the routing engine to compute paths
    between waypoints using road network graphs.
    """
    
    def __init__(self):
        """Initialize routing service."""
        self._engine = None
        tuning = get_runtime_tuning()
        self.base_weight = tuning.routing_base_weight
        self.default_speed_kmh = tuning.routing_default_speed_kmh
    
    @property
    def engine(self):
        """Lazy load routing engine."""
        if self._engine is None:
            try:
                from routing.shortest_path import ShortestPathRouter
                from graph.graph_loader import GraphLoader
                
                self._engine = {
                    'router': ShortestPathRouter(),
                    'loader': GraphLoader(),
                }
            except ImportError:
                logger.warning("Routing engine not available, using mock")
                self._engine = {'mock': True}
        return self._engine
    
    def compute_leg(
        self,
        start_lat: float,
        start_lon: float,
        end_lat: float,
        end_lon: float,
        use_fluid_routing: bool = True,
        hour_of_day: int | None = None,
    ) -> dict[str, Any]:
        """
        Compute a single route leg between two points.
        
        Args:
            start_lat: Starting latitude
            start_lon: Starting longitude
            end_lat: Ending latitude
            end_lon: Ending longitude
            use_fluid_routing: Apply traffic-based penalties
        
        Returns:
            Leg data with polyline, distance, duration, and instructions
        """
        logger.debug(
            f"Computing leg: ({start_lat}, {start_lon}) -> ({end_lat}, {end_lon})"
        )
        
        global _route_cache

        hour = hour_of_day if hour_of_day is not None else datetime.now().hour

        if os.getenv("ROUTING_USE_FLUID", "").strip().lower() in {"0", "false", "no", "off"}:
            use_fluid_routing = False

        cache_key = _cache_key(start_lat, start_lon, end_lat, end_lon, hour)
        cached = _route_cache.get(cache_key)
        if cached and cached['expires'] > time.time():
            return cached['result']

        if self.engine.get('mock'):
            result = self._compute_mock_leg(
                start_lat, start_lon, end_lat, end_lon
            )
            _route_cache[cache_key] = {
                'result': result,
                'expires': time.time() + _ROUTE_CACHE_TTL,
            }
            return result
        
        try:
            loader = self.engine.get('loader')

            dist_m = _haversine_m(start_lat, start_lon, end_lat, end_lon)
            floor_m = int(os.getenv("ROUTING_GRAPH_RADIUS_FLOOR_M", "1100"))
            cap_m = int(os.getenv("ROUTING_GRAPH_RADIUS_CAP_M", "4000"))
            frac = float(os.getenv("ROUTING_GRAPH_RADIUS_FRAC", "0.52"))
            radius_m = min(cap_m, max(floor_m, int(dist_m * frac)))

            from app.services.graph_warmup import get_warm_graph
            graph = get_warm_graph()

            if graph is None:
                try:
                    center_lat = (start_lat + end_lat) / 2
                    center_lon = (start_lon + end_lon) / 2
                    graph = loader.load_for_area(center_lat, center_lon, radius_m=radius_m)
                except Exception:
                    graph = None

            if graph is not None:
                try:
                    from app.services.traffic_state import get_traffic_state
                    traffic_state = get_traffic_state()
                    traffic_ratio = traffic_state.get("city_traffic_ratio", 1.0)

                    if loader is None:
                        from graph.graph_loader import GraphLoader

                        loader = GraphLoader()

                    start_node = loader.find_nearest_node(graph, start_lat, start_lon)
                    end_node = loader.find_nearest_node(graph, end_lat, end_lon)

                    from routing.fluid_routing import FluidRouter

                    traffic_calibration = traffic_ratio if use_fluid_routing else 1.0
                    route_type = "balanced" if use_fluid_routing else "shortest"

                    fluid_router = FluidRouter(
                        base_weight="length",
                        default_speed_kmh=self.default_speed_kmh,
                    )
                    result = fluid_router.compute_fluid_route(
                        graph=graph,
                        start_node=start_node,
                        end_node=end_node,
                        route_type=route_type,
                        hour_of_day=hour,
                        traffic_calibration=traffic_calibration,
                    )

                    from topology.tunnel_locking import TunnelLocking

                    tunnel_lock = TunnelLocking()
                    validated_path = tunnel_lock.validate_path(graph, result.path)
                    if validated_path:
                        result.path = validated_path
                        result.coordinates = fluid_router._path_to_coordinates(
                            graph,
                            validated_path,
                        )

                    instructions = self._generate_instructions_bearing(graph, result.path)
                    path_edges = max(0, len(result.path) - 1) if result.path else 0
                    result_dict = {
                        'polyline': result.coordinates,
                        'distance_m': result.total_distance,
                        'duration_s': result.total_time,
                        'instructions': instructions,
                        'routing_engine': 'fluid_osmnx',
                        'traffic_calibration': traffic_calibration,
                        'hour_of_day': hour,
                        'path_edge_count': path_edges,
                    }
                    logger.info(
                        "Routing engine used: {engine} for leg ({slat},{slon}) → ({elat},{elon})".format(
                            engine=result_dict['routing_engine'],
                            slat=start_lat,
                            slon=start_lon,
                            elat=end_lat,
                            elon=end_lon,
                        )
                    )
                    _route_cache[cache_key] = {
                        'result': result_dict,
                        'expires': time.time() + _ROUTE_CACHE_TTL,
                    }
                    if len(_route_cache) > 500:
                        now = time.time()
                        _route_cache = {k: v for k, v in _route_cache.items() if v['expires'] > now}
                    return result_dict
                except Exception:
                    raise  # bubble up to outer except below
        except Exception as e:
            logger.warning(f"OSMnx routing failed: {e}, trying Google fallback")

        google_key = os.getenv("GOOGLE_MAPS_API_KEY", "")
        if google_key:
            try:
                result = self._compute_google_directions_leg(
                    start_lat,
                    start_lon,
                    end_lat,
                    end_lon,
                    google_key,
                )
                logger.info(
                    "Routing engine used: {engine} for leg ({slat},{slon}) → ({elat},{elon})".format(
                        engine=result['routing_engine'],
                        slat=start_lat,
                        slon=start_lon,
                        elat=end_lat,
                        elon=end_lon,
                    )
                )
                _route_cache[cache_key] = {
                    'result': result,
                    'expires': time.time() + _ROUTE_CACHE_TTL,
                }
                if len(_route_cache) > 500:
                    now = time.time()
                    _route_cache = {k: v for k, v in _route_cache.items() if v['expires'] > now}
                return result
            except Exception as e:
                logger.warning(f"Google Directions fallback failed: {e}")
        
        result = self._compute_mock_leg(
            start_lat, start_lon, end_lat, end_lon
        )
        logger.info(
            "Routing engine used: {engine} for leg ({slat},{slon}) → ({elat},{elon})".format(
                engine=result['routing_engine'],
                slat=start_lat,
                slon=start_lon,
                elat=end_lat,
                elon=end_lon,
            )
        )
        _route_cache[cache_key] = {
            'result': result,
            'expires': time.time() + _ROUTE_CACHE_TTL,
        }
        if len(_route_cache) > 500:
            now = time.time()
            _route_cache = {k: v for k, v in _route_cache.items() if v['expires'] > now}
        return result

    def _compute_google_directions_leg(
        self,
        start_lat: float,
        start_lon: float,
        end_lat: float,
        end_lon: float,
        api_key: str,
    ) -> dict[str, Any]:
        import requests
        import polyline as pl

        response = requests.get(
            "https://maps.googleapis.com/maps/api/directions/json",
            params={
                "origin": f"{start_lat},{start_lon}",
                "destination": f"{end_lat},{end_lon}",
                "mode": "driving",
                "key": api_key,
            },
            timeout=8,
        )
        data = response.json()
        if data.get("status") != "OK":
            raise ValueError(f"Directions API: {data.get('status')}")

        leg = data["routes"][0]["legs"][0]
        encoded = data["routes"][0]["overview_polyline"]["points"]
        coords = [[lat, lon] for lat, lon in pl.decode(encoded)]

        instructions = []
        for step in leg.get("steps", []):
            raw = step.get("html_instructions", "")
            import re

            text = re.sub(r'<[^>]+>', '', raw).strip()
            if text:
                instructions.append(
                    {
                        "type": "maneuver",
                        "text": text,
                        "distance_m": step["distance"]["value"],
                    }
                )

        return {
            'polyline': coords,
            'distance_m': leg["distance"]["value"],
            'duration_s': leg["duration"]["value"],
            'instructions': instructions,
            'routing_engine': 'google_directions_fallback',
            'path_edge_count': max(0, len(coords) - 1),
        }
    
    def _compute_mock_leg(
        self,
        start_lat: float,
        start_lon: float,
        end_lat: float,
        end_lon: float
    ) -> dict[str, Any]:
        """
        Generate mock route data for development.
        
        Creates a simple straight-line route between points.
        """
        # Calculate straight-line distance using Haversine
        import math
        
        R = 6371000  # Earth radius in meters
        
        lat1, lon1 = math.radians(start_lat), math.radians(start_lon)
        lat2, lon2 = math.radians(end_lat), math.radians(end_lon)
        
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        
        a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
        c = 2 * math.asin(math.sqrt(a))
        
        distance = R * c
        
        # Estimate duration (assume 30 km/h average speed)
        duration = int(distance / (30 * 1000 / 3600))
        
        # Create simple polyline with intermediate points
        num_points = max(2, int(distance / 100))  # Point every ~100m
        polyline = []
        
        for i in range(num_points + 1):
            t = i / num_points
            lat = start_lat + t * (end_lat - start_lat)
            lon = start_lon + t * (end_lon - start_lon)
            polyline.append([lat, lon])
        
        # Generate simple instructions
        bearing = math.degrees(math.atan2(dlon, dlat)) if distance > 0 else 0.0
        direction = self._bearing_to_direction(bearing)
        instructions = [
            {'type': 'depart', 'text': f'Head {direction} for {distance:.0f} meters'},
            {'type': 'arrive', 'text': 'You have arrived'},
        ]
        
        return {
            'polyline': polyline,
            'distance_m': distance,
            'duration_s': duration,
            'instructions': instructions,
            'routing_engine': 'haversine_mock',
            'path_edge_count': max(0, len(polyline) - 1),
        }
    
    def _calculate_path_distance(self, graph, path: list) -> float:
        """Calculate the total distance of a path through the graph."""
        total = 0.0
        for i in range(len(path) - 1):
            edge_data = graph.get_edge_data(path[i], path[i+1])
            if edge_data:
                # Get first edge if multiple
                if isinstance(edge_data, dict) and 0 in edge_data:
                    total += edge_data[0].get('length', 0)
                else:
                    total += edge_data.get('length', 0)
        return total
    
    def _estimate_duration(self, distance_m: float) -> int:
        """Estimate travel duration based on distance."""
        avg_speed_mps = max(self.default_speed_kmh, 1.0) * 1000 / 3600
        return int(distance_m / avg_speed_mps)
    
    def _generate_instructions_bearing(self, graph, path: list) -> list[dict]:
        """Generate turn-by-turn instructions based on bearing changes."""
        if len(path) < 2:
            return [{"type": "arrive", "text": "Arrive at destination"}]

        def bearing(n1, n2):
            p1 = graph.nodes[n1]
            p2 = graph.nodes[n2]
            lat1, lon1 = math.radians(p1['y']), math.radians(p1['x'])
            lat2, lon2 = math.radians(p2['y']), math.radians(p2['x'])
            dlon = lon2 - lon1
            x = math.sin(dlon) * math.cos(lat2)
            y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dlon)
            return (math.degrees(math.atan2(x, y)) + 360) % 360

        def street_name(u, v):
            data = graph.get_edge_data(u, v)
            if data:
                edge = list(data.values())[0]
                name = edge.get('name', '')
                if isinstance(name, list):
                    name = name[0]
                return name or edge.get('highway', 'road')
            return 'road'

        instructions = [{"type": "depart", "text": "Start navigation"}]
        for i in range(1, len(path) - 1):
            b_in = bearing(path[i - 1], path[i])
            b_out = bearing(path[i], path[i + 1])
            angle = (b_out - b_in + 360) % 360
            street = street_name(path[i], path[i + 1])
            if 30 < angle < 150:
                instructions.append({
                    "type": "turn_right",
                    "text": f"Turn right onto {street}",
                })
            elif 210 < angle < 330:
                instructions.append({
                    "type": "turn_left",
                    "text": f"Turn left onto {street}",
                })
        instructions.append({"type": "arrive", "text": "You have arrived"})
        return instructions

    def _bearing_to_direction(self, bearing: float) -> str:
        directions = [
            "north",
            "northeast",
            "east",
            "southeast",
            "south",
            "southwest",
            "west",
            "northwest",
        ]
        index = int(((bearing + 22.5) % 360) / 45)
        return directions[index]
