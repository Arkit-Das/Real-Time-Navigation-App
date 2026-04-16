"""
OSM Downloader Module

Handles downloading OpenStreetMap data for routing.
"""

import os
from typing import Optional, Tuple
from datetime import datetime

import osmnx as ox
import networkx as nx


class OSMDownloader:
    """
    Downloader for OpenStreetMap road network data.
    
    Provides methods to download road networks for various
    geographic specifications (point, bounding box, place name).
    """
    
    def __init__(
        self,
        cache_dir: str = "../../../osm-data/graph_cache",
        network_type: str = "drive",
    ):
        """
        Initialize OSM downloader.
        
        Args:
            cache_dir: Directory for caching downloaded data
            network_type: Default network type (drive, walk, bike, all)
        """
        self.cache_dir = os.path.abspath(cache_dir)
        self.network_type = network_type
        
        # Configure OSMnx settings
        ox.settings.use_cache = True
        ox.settings.cache_folder = cache_dir
        ox.settings.log_console = True
        
        # Ensure cache directory exists
        os.makedirs(self.cache_dir, exist_ok=True)
    
    def download_from_point(
        self,
        lat: float,
        lon: float,
        radius_m: int = 5000,
        simplify: bool = True,
    ) -> Tuple[nx.MultiDiGraph, dict]:
        """
        Download road network around a point.
        
        Args:
            lat: Center latitude
            lon: Center longitude
            radius_m: Radius in meters
            simplify: Whether to simplify the graph
        
        Returns:
            Tuple of (graph, metadata)
        """
        print(f"Downloading OSM data around ({lat}, {lon}), radius={radius_m}m...")
        
        graph = ox.graph_from_point(
            (lat, lon),
            dist=radius_m,
            network_type=self.network_type,
            simplify=simplify,
        )
        
        metadata = {
            'type': 'point',
            'center': {'lat': lat, 'lon': lon},
            'radius_m': radius_m,
            'network_type': self.network_type,
            'node_count': graph.number_of_nodes(),
            'edge_count': graph.number_of_edges(),
            'downloaded_at': datetime.utcnow().isoformat() + 'Z',
        }
        
        print(f"Downloaded {metadata['node_count']} nodes, "
              f"{metadata['edge_count']} edges")
        
        return graph, metadata
    
    def download_from_bbox(
        self,
        north: float,
        south: float,
        east: float,
        west: float,
        simplify: bool = True,
    ) -> Tuple[nx.MultiDiGraph, dict]:
        """
        Download road network within a bounding box.
        
        Args:
            north: Northern latitude bound
            south: Southern latitude bound
            east: Eastern longitude bound
            west: Western longitude bound
            simplify: Whether to simplify the graph
        
        Returns:
            Tuple of (graph, metadata)
        """
        print(f"Downloading OSM data for bbox ({south},{west}) to ({north},{east})...")
        
        graph = ox.graph_from_bbox(
            north=north,
            south=south,
            east=east,
            west=west,
            network_type=self.network_type,
            simplify=simplify,
        )
        
        metadata = {
            'type': 'bbox',
            'bounds': {
                'north': north,
                'south': south,
                'east': east,
                'west': west,
            },
            'network_type': self.network_type,
            'node_count': graph.number_of_nodes(),
            'edge_count': graph.number_of_edges(),
            'downloaded_at': datetime.utcnow().isoformat() + 'Z',
        }
        
        print(f"Downloaded {metadata['node_count']} nodes, "
              f"{metadata['edge_count']} edges")
        
        return graph, metadata
    
    def download_from_place(
        self,
        place_name: str,
        simplify: bool = True,
    ) -> Tuple[nx.MultiDiGraph, dict]:
        """
        Download road network for a named place.
        
        Args:
            place_name: Name of the place (e.g., "Jalgaon, Maharashtra, India")
            simplify: Whether to simplify the graph
        
        Returns:
            Tuple of (graph, metadata)
        """
        print(f"Downloading OSM data for {place_name}...")
        
        graph = ox.graph_from_place(
            place_name,
            network_type=self.network_type,
            simplify=simplify,
        )
        
        metadata = {
            'type': 'place',
            'place_name': place_name,
            'network_type': self.network_type,
            'node_count': graph.number_of_nodes(),
            'edge_count': graph.number_of_edges(),
            'downloaded_at': datetime.utcnow().isoformat() + 'Z',
        }
        
        print(f"Downloaded {metadata['node_count']} nodes, "
              f"{metadata['edge_count']} edges")
        
        return graph, metadata
    
    def download_from_address(
        self,
        address: str,
        radius_m: int = 2000,
        simplify: bool = True,
    ) -> Tuple[nx.MultiDiGraph, dict]:
        """
        Download road network around an address.
        
        Args:
            address: Street address for geocoding
            radius_m: Radius in meters
            simplify: Whether to simplify the graph
        
        Returns:
            Tuple of (graph, metadata)
        """
        print(f"Downloading OSM data around address: {address}")
        
        graph = ox.graph_from_address(
            address,
            dist=radius_m,
            network_type=self.network_type,
            simplify=simplify,
        )
        
        metadata = {
            'type': 'address',
            'address': address,
            'radius_m': radius_m,
            'network_type': self.network_type,
            'node_count': graph.number_of_nodes(),
            'edge_count': graph.number_of_edges(),
            'downloaded_at': datetime.utcnow().isoformat() + 'Z',
        }
        
        print(f"Downloaded {metadata['node_count']} nodes, "
              f"{metadata['edge_count']} edges")
        
        return graph, metadata
    
    def save_graph(
        self,
        graph: nx.MultiDiGraph,
        filename: str,
        metadata: Optional[dict] = None,
    ) -> str:
        """
        Save a graph to a GraphML file.
        
        Args:
            graph: NetworkX graph to save
            filename: Output filename (without extension)
            metadata: Optional metadata to save as JSON
        
        Returns:
            Path to the saved file
        """
        import json
        
        # Add .graphml extension if not present
        if not filename.endswith('.graphml'):
            filename = f"{filename}.graphml"
        
        filepath = os.path.join(self.cache_dir, filename)
        
        ox.save_graphml(graph, filepath)
        print(f"Saved graph to: {filepath}")
        
        # Save metadata
        if metadata:
            metadata_path = filepath.replace('.graphml', '_metadata.json')
            with open(metadata_path, 'w') as f:
                json.dump(metadata, f, indent=2)
            print(f"Saved metadata to: {metadata_path}")
        
        return filepath
