"""
Fluid Routing Module

Implements adaptive routing with dynamic penalty weights.
This is the core innovation of RTNAi - routes that adapt
to real-time conditions and path importance.
"""

from typing import Optional, List, Dict, Tuple, Any
from dataclasses import dataclass

import networkx as nx

from routing.penalty_model import PenaltyModel


@dataclass
class FluidRouteResult:
    """Result of a fluid routing computation."""
    
    path: List[int]
    coordinates: List[List[float]]
    total_distance: float
    total_time: float
    penalties_applied: Dict[str, float]
    route_type: str
    waypoints: List[Dict[str, Any]]


class FluidRouter:
    """
    Fluid Router for adaptive navigation.
    
    Unlike traditional routing that uses fixed edge weights,
    fluid routing dynamically adjusts weights based on:
    - Real-time traffic conditions
    - Path criticality (tunnel locking)
    - User preferences
    - Historical patterns
    """
    
    def __init__(
        self,
        base_weight: str = "length",
        default_speed_kmh: float = 40.0,
    ):
        """
        Initialize fluid router.
        
        Args:
            base_weight: Base edge weight attribute
            default_speed_kmh: Default speed assumption
        """
        self.base_weight = base_weight
        self.default_speed_kmh = default_speed_kmh
        self.penalty_model = PenaltyModel()
        
        # Penalty weights (can be updated dynamically)
        self.penalties: Dict[str, float] = {
            'traffic': 1.0,        # Traffic congestion multiplier
            'turns': 0.1,          # Penalty per turn
            'highway_avoid': 1.0,  # Highway avoidance factor
            'toll_avoid': 1.0,     # Toll road avoidance
            'tunnel_lock': 1.0,    # Tunnel locking factor
        }
    
    def compute_fluid_route(
        self,
        graph: nx.MultiDiGraph,
        start_node: int,
        end_node: int,
        waypoints: Optional[List[int]] = None,
        traffic_data: Optional[Dict[Tuple[int, int], float]] = None,
        avoid_edges: Optional[List[Tuple[int, int]]] = None,
        prefer_edges: Optional[List[Tuple[int, int]]] = None,
        route_type: str = "balanced",
        hour_of_day: Optional[int] = None,
    ) -> FluidRouteResult:
        """
        Compute an adaptive fluid route.
        
        This is the main routing function that applies dynamic
        penalties to find the optimal path given current conditions.
        
        Args:
            graph: NetworkX graph
            start_node: Starting node ID
            end_node: Ending node ID
            waypoints: Optional intermediate waypoints
            traffic_data: Real-time traffic multipliers per edge
            avoid_edges: Edges to avoid or penalize heavily
            prefer_edges: Edges to prefer with reduced weight
            route_type: Routing strategy (fastest, shortest, balanced)
        
        Returns:
            FluidRouteResult with path and metadata
        """
        # Create a modified graph with adjusted weights
        adjusted_graph = self._apply_penalties(
            graph,
            traffic_data,
            avoid_edges,
            prefer_edges,
            route_type,
            hour_of_day,
        )
        
        # Build complete path through waypoints
        if waypoints:
            full_path = self._route_through_waypoints(
                adjusted_graph,
                start_node,
                waypoints,
                end_node,
            )
        else:
            full_path = self._find_path(
                adjusted_graph,
                start_node,
                end_node,
                route_type,
            )
        
        # Calculate metrics
        total_distance, total_time = self._calculate_metrics(
            graph,  # Use original graph for actual distances
            full_path,
            hour_of_day,
        )
        
        # Convert to coordinates
        coordinates = self._path_to_coordinates(graph, full_path)
        
        # Build waypoint info
        waypoint_info = self._build_waypoint_info(
            graph,
            [start_node] + (waypoints or []) + [end_node],
        )
        
        return FluidRouteResult(
            path=full_path,
            coordinates=coordinates,
            total_distance=total_distance,
            total_time=total_time,
            penalties_applied=self.penalties.copy(),
            route_type=route_type,
            waypoints=waypoint_info,
        )
    
    def update_penalties(self, penalties: Dict[str, float]) -> None:
        """
        Update penalty weights dynamically.
        
        Args:
            penalties: Dictionary of penalty name to weight
        """
        self.penalties.update(penalties)
    
    def set_tunnel_lock(
        self,
        graph: nx.MultiDiGraph,
        locked_path: List[int],
        lock_strength: float = 0.5,
    ) -> None:
        """
        Apply tunnel locking to force route through specific nodes.
        
        Tunnel locking reduces the weight of edges along a
        critical path to ensure the route passes through them.
        
        Args:
            graph: NetworkX graph
            locked_path: Path of nodes to lock
            lock_strength: How strongly to lock (0-1)
        """
        for i in range(len(locked_path) - 1):
            u, v = locked_path[i], locked_path[i + 1]
            
            if graph.has_edge(u, v):
                for key in graph[u][v]:
                    current_weight = graph[u][v][key].get(self.base_weight, 1)
                    adjusted_weight = current_weight * (1 - lock_strength)
                    graph[u][v][key]['fluid_weight'] = max(0.1, adjusted_weight)
    
    def _apply_penalties(
        self,
        graph: nx.MultiDiGraph,
        traffic_data: Optional[Dict[Tuple[int, int], float]],
        avoid_edges: Optional[List[Tuple[int, int]]],
        prefer_edges: Optional[List[Tuple[int, int]]],
        route_type: str,
        hour_of_day: Optional[int],
    ) -> nx.MultiDiGraph:
        """Apply penalties to create adjusted graph weights."""
        # Work with a copy to avoid modifying original
        G = graph.copy()
        
        # Route type multipliers
        if route_type == "fastest":
            time_weight = 1.5
            dist_weight = 0.5
        elif route_type == "shortest":
            time_weight = 0.5
            dist_weight = 1.5
        else:  # balanced
            time_weight = 1.0
            dist_weight = 1.0
        
        for u, v, key, data in G.edges(keys=True, data=True):
            base = float(data.get(self.base_weight, 100))

            # Temporal travel time component based on road type + hour profile.
            time_component = self.penalty_model.estimate_travel_time_seconds(
                data,
                hour=hour_of_day,
                default_speed_kmh=self.default_speed_kmh,
            )

            # Apply live traffic override if provided.
            if traffic_data and (u, v) in traffic_data:
                time_component *= traffic_data[(u, v)] * self.penalties['traffic']
            
            # Calculate fluid weight
            fluid_weight = (
                dist_weight * base +
                time_weight * time_component
            )
            
            # Apply avoid penalty
            if avoid_edges and (u, v) in avoid_edges:
                fluid_weight *= 10.0
            
            # Apply prefer bonus
            if prefer_edges and (u, v) in prefer_edges:
                fluid_weight *= 0.5
            
            # Store fluid weight
            G[u][v][key]['fluid_weight'] = fluid_weight
        
        return G
    
    def _find_path(
        self,
        graph: nx.MultiDiGraph,
        start: int,
        end: int,
        route_type: str,
    ) -> List[int]:
        """Find path using fluid weights."""
        try:
            return nx.shortest_path(
                graph,
                start,
                end,
                weight='fluid_weight',
            )
        except nx.NetworkXNoPath:
            # Fallback to base weight
            return nx.shortest_path(
                graph,
                start,
                end,
                weight=self.base_weight,
            )
    
    def _route_through_waypoints(
        self,
        graph: nx.MultiDiGraph,
        start: int,
        waypoints: List[int],
        end: int,
    ) -> List[int]:
        """Build path through all waypoints."""
        full_path = []
        
        points = [start] + waypoints + [end]
        
        for i in range(len(points) - 1):
            segment = self._find_path(
                graph,
                points[i],
                points[i + 1],
                "balanced",
            )
            
            # Avoid duplicating nodes at waypoints
            if full_path and segment:
                segment = segment[1:]
            
            full_path.extend(segment)
        
        return full_path
    
    def _calculate_metrics(
        self,
        graph: nx.MultiDiGraph,
        path: List[int],
        hour_of_day: Optional[int],
    ) -> Tuple[float, float]:
        """Calculate total distance and time for a path."""
        total_distance = 0.0
        total_time = 0.0
        
        for i in range(len(path) - 1):
            u, v = path[i], path[i + 1]
            edge_data = graph.get_edge_data(u, v)
            
            if edge_data:
                # Get first edge's data
                data = list(edge_data.values())[0]
                
                distance = data.get(self.base_weight, 100)
                total_distance += distance

                # Travel time includes temporal penalties for measurable fluidity.
                total_time += self.penalty_model.estimate_travel_time_seconds(
                    data,
                    hour=hour_of_day,
                    default_speed_kmh=self.default_speed_kmh,
                )
        
        return total_distance, total_time
    
    def _path_to_coordinates(
        self,
        graph: nx.MultiDiGraph,
        path: List[int],
    ) -> List[List[float]]:
        """Convert node path to coordinate list."""
        coordinates = []
        
        for node in path:
            node_data = graph.nodes[node]
            lat = node_data.get('y')
            lon = node_data.get('x')
            
            if lat is not None and lon is not None:
                coordinates.append([lat, lon])
        
        return coordinates
    
    def _build_waypoint_info(
        self,
        graph: nx.MultiDiGraph,
        waypoint_nodes: List[int],
    ) -> List[Dict[str, Any]]:
        """Build waypoint metadata."""
        waypoints = []
        
        for i, node in enumerate(waypoint_nodes):
            node_data = graph.nodes.get(node, {})
            
            waypoint_type = "start" if i == 0 else (
                "end" if i == len(waypoint_nodes) - 1 else "waypoint"
            )
            
            waypoints.append({
                'node_id': node,
                'type': waypoint_type,
                'lat': node_data.get('y'),
                'lon': node_data.get('x'),
                'street_name': node_data.get('street_name', 'Unknown'),
            })
        
        return waypoints
