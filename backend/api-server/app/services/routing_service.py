"""
Routing Service

Provides routing functionality using the routing engine.
"""

from typing import Any
import math

from app.utils.logger import get_logger
from app.runtime_control import get_runtime_tuning

logger = get_logger(__name__)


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
        
        if self.engine.get('mock'):
            return self._compute_mock_leg(
                start_lat, start_lon, end_lat, end_lon
            )
        
        try:
            router = self.engine['router']
            loader = self.engine['loader']
            
            # Load graph for the area
            graph = loader.load_for_area(
                (start_lat + end_lat) / 2,
                (start_lon + end_lon) / 2,
            )
            
            # Find nearest nodes
            start_node = loader.find_nearest_node(graph, start_lat, start_lon)
            end_node = loader.find_nearest_node(graph, end_lat, end_lon)
            
            # Compute route
            if use_fluid_routing:
                from routing.fluid_routing import FluidRouter
                fluid_router = FluidRouter(
                    base_weight=self.base_weight,
                    default_speed_kmh=self.default_speed_kmh,
                )
                fluid_result = fluid_router.compute_fluid_route(
                    graph=graph,
                    start_node=start_node,
                    end_node=end_node,
                    route_type="balanced",
                )
                path = fluid_result.path
                distance = float(fluid_result.total_distance)
                duration = int(fluid_result.total_time)
                polyline = fluid_result.coordinates
            else:
                path, weight = router.shortest_path(graph, start_node, end_node)
                # Convert path to coordinates
                polyline = loader.path_to_coordinates(graph, path)
            
                # Calculate distance and duration
                distance = self._calculate_path_distance(graph, path)
                duration = self._estimate_duration(distance)
            
            # Generate instructions
            instructions = self._generate_instructions(graph, path)
            
            return {
                'polyline': polyline,
                'distance_m': distance,
                'duration_s': duration,
                'instructions': instructions,
            }
        
        except Exception as e:
            logger.error(f"Routing failed: {e}")
            # Fallback to mock
            return self._compute_mock_leg(
                start_lat, start_lon, end_lat, end_lon
            )
    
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
        instructions = [
            {'type': 'depart', 'text': 'Start navigation'},
            {'type': 'straight', 'text': f'Continue for {distance:.0f} meters'},
            {'type': 'arrive', 'text': 'Arrive at destination'},
        ]
        
        return {
            'polyline': polyline,
            'distance_m': distance,
            'duration_s': duration,
            'instructions': instructions,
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
    
    def _generate_instructions(self, graph, path: list) -> list[dict]:
        """Generate turn-by-turn instructions for a path."""
        # Simplified instruction generation
        # TODO: Implement proper turn detection based on angles
        instructions = [
            {'type': 'depart', 'text': 'Start navigation'},
        ]
        
        if len(path) > 2:
            instructions.append({
                'type': 'straight',
                'text': 'Continue on route',
            })
        
        instructions.append({
            'type': 'arrive',
            'text': 'Arrive at destination',
        })
        
        return instructions
