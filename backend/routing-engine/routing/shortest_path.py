"""
Shortest Path Module

Provides shortest path algorithms for route computation.
"""

from typing import Optional, Tuple, List

import networkx as nx


class ShortestPathRouter:
    """
    Router using shortest path algorithms.
    
    Implements various shortest path algorithms for
    computing optimal routes through road networks.
    """
    
    def __init__(self, weight: str = "length"):
        """
        Initialize shortest path router.
        
        Args:
            weight: Edge attribute to use as weight (length, travel_time, etc.)
        """
        self.weight = weight
    
    def shortest_path(
        self,
        graph: nx.MultiDiGraph,
        start_node: int,
        end_node: int,
        weight: Optional[str] = None,
    ) -> Tuple[List[int], float]:
        """
        Compute the shortest path between two nodes.
        
        Uses Dijkstra's algorithm by default.
        
        Args:
            graph: NetworkX graph
            start_node: Starting node ID
            end_node: Ending node ID
            weight: Edge weight attribute (overrides default)
        
        Returns:
            Tuple of (path as list of node IDs, total weight)
        
        Raises:
            nx.NetworkXNoPath: If no path exists
        """
        w = weight or self.weight
        
        path = nx.shortest_path(
            graph,
            start_node,
            end_node,
            weight=w,
        )
        
        path_weight = nx.shortest_path_length(
            graph,
            start_node,
            end_node,
            weight=w,
        )
        
        return path, path_weight
    
    def astar_path(
        self,
        graph: nx.MultiDiGraph,
        start_node: int,
        end_node: int,
        heuristic: Optional[callable] = None,
        weight: Optional[str] = None,
    ) -> Tuple[List[int], float]:
        """
        Compute path using A* algorithm.
        
        A* is often faster than Dijkstra when a good heuristic
        is available, such as geographic distance.
        
        Args:
            graph: NetworkX graph
            start_node: Starting node ID
            end_node: Ending node ID
            heuristic: Heuristic function h(u, v) estimating distance
            weight: Edge weight attribute
        
        Returns:
            Tuple of (path, total weight)
        """
        w = weight or self.weight
        
        # Default heuristic using geographic distance
        if heuristic is None:
            def geo_heuristic(u, v):
                return self._geographic_distance(graph, u, v)
            heuristic = geo_heuristic
        
        path = nx.astar_path(
            graph,
            start_node,
            end_node,
            heuristic=heuristic,
            weight=w,
        )
        
        # Calculate total weight
        total_weight = 0
        for i in range(len(path) - 1):
            edge_data = graph.get_edge_data(path[i], path[i + 1])
            if edge_data:
                # Get minimum weight if multiple edges
                min_weight = float('inf')
                for key, data in edge_data.items():
                    edge_weight = data.get(w, 1)
                    min_weight = min(min_weight, edge_weight)
                total_weight += min_weight
        
        return path, total_weight
    
    def bidirectional_dijkstra(
        self,
        graph: nx.MultiDiGraph,
        start_node: int,
        end_node: int,
        weight: Optional[str] = None,
    ) -> Tuple[List[int], float]:
        """
        Compute path using bidirectional Dijkstra.
        
        This can be faster for large graphs as it explores
        from both ends simultaneously.
        
        Args:
            graph: NetworkX graph
            start_node: Starting node ID
            end_node: Ending node ID
            weight: Edge weight attribute
        
        Returns:
            Tuple of (path, total weight)
        """
        w = weight or self.weight
        
        path_weight, path = nx.bidirectional_dijkstra(
            graph,
            start_node,
            end_node,
            weight=w,
        )
        
        return path, path_weight
    
    def k_shortest_paths(
        self,
        graph: nx.MultiDiGraph,
        start_node: int,
        end_node: int,
        k: int = 3,
        weight: Optional[str] = None,
    ) -> List[Tuple[List[int], float]]:
        """
        Find k shortest paths between two nodes.
        
        Useful for providing alternative routes.
        
        Args:
            graph: NetworkX graph
            start_node: Starting node ID
            end_node: Ending node ID
            k: Number of paths to find
            weight: Edge weight attribute
        
        Returns:
            List of (path, weight) tuples
        """
        w = weight or self.weight
        
        results = []
        
        try:
            paths = nx.shortest_simple_paths(
                graph,
                start_node,
                end_node,
                weight=w,
            )
            
            for i, path in enumerate(paths):
                if i >= k:
                    break
                
                # Calculate path weight
                total_weight = 0
                for j in range(len(path) - 1):
                    edge_data = graph.get_edge_data(path[j], path[j + 1])
                    if edge_data:
                        min_weight = min(
                            data.get(w, 1) for data in edge_data.values()
                        )
                        total_weight += min_weight
                
                results.append((path, total_weight))
        
        except nx.NetworkXNoPath:
            pass
        
        return results
    
    def _geographic_distance(
        self,
        graph: nx.MultiDiGraph,
        u: int,
        v: int,
    ) -> float:
        """
        Calculate geographic distance between two nodes.
        
        Uses Haversine formula for accurate distance.
        """
        import math
        
        node_u = graph.nodes[u]
        node_v = graph.nodes[v]
        
        lat1 = math.radians(node_u.get('y', 0))
        lon1 = math.radians(node_u.get('x', 0))
        lat2 = math.radians(node_v.get('y', 0))
        lon2 = math.radians(node_v.get('x', 0))
        
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        
        a = math.sin(dlat / 2) ** 2 + \
            math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
        c = 2 * math.asin(math.sqrt(a))
        
        # Earth radius in meters
        r = 6371000
        
        return c * r
