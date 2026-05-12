"""
Graph Loader Module

Handles loading and caching of road network graphs from OSM data.
"""

import os
import json
from typing import Optional, Tuple
from datetime import datetime

import osmnx as ox
import networkx as nx

from utils.coordinate_utils import haversine_distance


class GraphLoader:
    """
    Loader for OSM road network graphs.
    
    Handles downloading, caching, and loading of road network
    graphs using OSMnx and NetworkX.
    """
    
    def __init__(self, cache_dir: str = "../../../osm-data/graph_cache"):
        """
        Initialize graph loader.
        
        Args:
            cache_dir: Directory for caching graph files
        """
        self.cache_dir = cache_dir
        self._loaded_graphs: dict[str, nx.MultiDiGraph] = {}
        
        # Ensure cache directory exists
        os.makedirs(cache_dir, exist_ok=True)
        
        # Configure OSMnx
        ox.settings.use_cache = True
        ox.settings.cache_folder = cache_dir
    
    def load_for_area(
        self,
        center_lat: float,
        center_lon: float,
        radius_m: int = 5000,
    ) -> nx.MultiDiGraph:
        """
        Load or download graph for a circular area.
        
        Args:
            center_lat: Center latitude
            center_lon: Center longitude
            radius_m: Radius in meters
        
        Returns:
            NetworkX MultiDiGraph of the road network
        """
        cache_key = self._get_cache_key(center_lat, center_lon, radius_m)
        
        # Check memory cache
        if cache_key in self._loaded_graphs:
            return self._loaded_graphs[cache_key]
        
        # Check file cache
        cached_path = self._get_cache_path(cache_key)
        if os.path.exists(cached_path):
            graph = self._load_from_cache(cached_path)
            if graph:
                self._loaded_graphs[cache_key] = graph
                return graph
        
        # Download from OSM
        graph = self._download_graph(center_lat, center_lon, radius_m)
        
        # Cache the graph
        self._save_to_cache(graph, cached_path, center_lat, center_lon, radius_m)
        self._loaded_graphs[cache_key] = graph
        
        return graph
    
    def load_for_city(
        self,
        city_name: str,
        network_type: str = "drive",
    ) -> nx.MultiDiGraph:
        """
        Load graph for an entire city by name.
        
        Args:
            city_name: Name of the city (e.g., "Jalgaon, Maharashtra, India")
            network_type: Type of network (drive, walk, bike, all)
        
        Returns:
            NetworkX MultiDiGraph of the road network
        """
        cache_key = f"city_{city_name.lower().replace(' ', '_')}_{network_type}"
        
        # Check memory cache
        if cache_key in self._loaded_graphs:
            return self._loaded_graphs[cache_key]
        
        # Check file cache
        cached_path = self._get_cache_path(cache_key)
        if os.path.exists(cached_path):
            graph = self._load_from_cache(cached_path)
            if graph:
                self._loaded_graphs[cache_key] = graph
                return graph
        
        # Download from OSM
        # Note: simplify=True is the default in graph_from_place; do NOT call
        # ox.simplify_graph() separately — it was removed in OSMnx >= 2.0.
        print(f"Downloading road network for {city_name}...")
        graph = ox.graph_from_place(city_name, network_type=network_type, simplify=True)
        
        # Cache the graph
        self._save_to_cache(graph, cached_path)
        self._loaded_graphs[cache_key] = graph
        
        return graph
    
    def load_from_file(self, filepath: str) -> nx.MultiDiGraph:
        """
        Load graph from a GraphML file.
        
        Args:
            filepath: Path to the GraphML file
        
        Returns:
            NetworkX MultiDiGraph
        """
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"Graph file not found: {filepath}")
        
        return ox.load_graphml(filepath)
    
    def find_nearest_node(
        self,
        graph: nx.MultiDiGraph,
        lat: float,
        lon: float,
    ) -> int:
        """
        Find the nearest graph node to a coordinate.
        
        Args:
            graph: NetworkX graph
            lat: Latitude
            lon: Longitude
        
        Returns:
            Node ID of the nearest node
        """
        return ox.nearest_nodes(graph, lon, lat)
    
    def find_nearest_edge(
        self,
        graph: nx.MultiDiGraph,
        lat: float,
        lon: float,
    ) -> Tuple[int, int, int]:
        """
        Find the nearest edge to a coordinate.
        
        Args:
            graph: NetworkX graph
            lat: Latitude
            lon: Longitude
        
        Returns:
            Tuple of (u, v, key) for the nearest edge
        """
        return ox.nearest_edges(graph, lon, lat)
    
    def path_to_coordinates(
        self,
        graph: nx.MultiDiGraph,
        path: list[int],
    ) -> list[list[float]]:
        """
        Convert a path of node IDs to coordinate pairs.
        
        Args:
            graph: NetworkX graph
            path: List of node IDs
        
        Returns:
            List of [lat, lon] coordinate pairs
        """
        coordinates = []
        
        for node in path:
            node_data = graph.nodes[node]
            lat = node_data.get('y', node_data.get('lat'))
            lon = node_data.get('x', node_data.get('lon'))
            
            if lat is not None and lon is not None:
                coordinates.append([lat, lon])
        
        return coordinates
    
    def _download_graph(
        self,
        center_lat: float,
        center_lon: float,
        radius_m: int,
    ) -> nx.MultiDiGraph:
        """Download graph from OSM using OSMnx."""
        print(f"Downloading road network around ({center_lat}, {center_lon})...")
        
        graph = ox.graph_from_point(
            (center_lat, center_lon),
            dist=radius_m,
            network_type="drive",
            simplify=True,
        )
        
        print(f"Downloaded graph with {graph.number_of_nodes()} nodes "
              f"and {graph.number_of_edges()} edges")
        
        return graph
    
    def _get_cache_key(
        self,
        lat: float,
        lon: float,
        radius: int,
    ) -> str:
        """Generate cache key from parameters."""
        # Round coordinates to reduce cache fragmentation
        lat_rounded = round(lat, 2)
        lon_rounded = round(lon, 2)
        return f"graph_{lat_rounded}_{lon_rounded}_{radius}"
    
    def _get_cache_path(self, cache_key: str) -> str:
        """Get full path for a cache file."""
        return os.path.join(self.cache_dir, f"{cache_key}.graphml")
    
    def _load_from_cache(self, path: str) -> Optional[nx.MultiDiGraph]:
        """Load graph from cache file."""
        try:
            return ox.load_graphml(path)
        except Exception as e:
            print(f"Failed to load cached graph: {e}")
            return None
    
    def _save_to_cache(
        self,
        graph: nx.MultiDiGraph,
        path: str,
        center_lat: float = None,
        center_lon: float = None,
        radius_m: int = None,
    ) -> None:
        """Save graph to cache file."""
        try:
            # Save graph
            ox.save_graphml(graph, path)
            
            # Save metadata
            if center_lat is not None:
                metadata_path = path.replace('.graphml', '_metadata.json')
                metadata = {
                    'center': {
                        'lat': center_lat,
                        'lon': center_lon,
                    },
                    'radius_m': radius_m,
                    'node_count': graph.number_of_nodes(),
                    'edge_count': graph.number_of_edges(),
                    'created_at': datetime.utcnow().isoformat() + 'Z',
                }
                with open(metadata_path, 'w') as f:
                    json.dump(metadata, f, indent=2)
            
            print(f"Saved graph to cache: {path}")
        except Exception as e:
            print(f"Failed to cache graph: {e}")
