#!/usr/bin/env python3
"""
Download OSM Data Script

Downloads OpenStreetMap road network data for routing.
"""

import os
import argparse
import json
from datetime import datetime


def download_for_city(city_name: str, output_dir: str, network_type: str = "drive"):
    """
    Download road network for a city.
    
    Args:
        city_name: Name of the city to download
        output_dir: Output directory for files
        network_type: Network type (drive, walk, bike, all)
    """
    try:
        import osmnx as ox
    except ImportError:
        print("ERROR: osmnx not installed. Run: pip install osmnx")
        return
    
    print(f"Downloading road network for {city_name}...")
    print(f"Network type: {network_type}")
    
    # Configure OSMnx
    ox.settings.log_console = True
    ox.settings.use_cache = True
    
    # Download graph
    try:
        graph = ox.graph_from_place(
            city_name,
            network_type=network_type,
            simplify=True,
        )
    except Exception as e:
        print(f"ERROR: Failed to download graph: {e}")
        return
    
    # Statistics
    print(f"\nGraph Statistics:")
    print(f"  Nodes: {graph.number_of_nodes()}")
    print(f"  Edges: {graph.number_of_edges()}")
    
    # Ensure output directory exists
    os.makedirs(output_dir, exist_ok=True)
    
    # Generate filename
    safe_name = city_name.lower().replace(" ", "_").replace(",", "")
    timestamp = datetime.now().strftime("%Y%m%d")
    filename = f"{safe_name}_{network_type}_{timestamp}"
    
    # Save GraphML
    graphml_path = os.path.join(output_dir, f"{filename}.graphml")
    ox.save_graphml(graph, graphml_path)
    print(f"\nSaved GraphML: {graphml_path}")
    
    # Save metadata
    metadata = {
        "city": city_name,
        "network_type": network_type,
        "node_count": graph.number_of_nodes(),
        "edge_count": graph.number_of_edges(),
        "downloaded_at": datetime.utcnow().isoformat() + "Z",
        "osmnx_version": ox.__version__,
    }
    
    metadata_path = os.path.join(output_dir, f"{filename}_metadata.json")
    with open(metadata_path, "w") as f:
        json.dump(metadata, f, indent=2)
    print(f"Saved metadata: {metadata_path}")
    
    return graphml_path


def download_for_bbox(
    north: float,
    south: float,
    east: float,
    west: float,
    output_dir: str,
    network_type: str = "drive",
):
    """
    Download road network for a bounding box.
    
    Args:
        north: Northern latitude bound
        south: Southern latitude bound
        east: Eastern longitude bound
        west: Western longitude bound
        output_dir: Output directory
        network_type: Network type
    """
    try:
        import osmnx as ox
    except ImportError:
        print("ERROR: osmnx not installed. Run: pip install osmnx")
        return
    
    print(f"Downloading road network for bbox...")
    print(f"  North: {north}, South: {south}")
    print(f"  East: {east}, West: {west}")
    
    # Configure OSMnx
    ox.settings.log_console = True
    ox.settings.use_cache = True
    
    # Download graph
    try:
        graph = ox.graph_from_bbox(
            north=north,
            south=south,
            east=east,
            west=west,
            network_type=network_type,
            simplify=True,
        )
    except Exception as e:
        print(f"ERROR: Failed to download graph: {e}")
        return
    
    # Statistics
    print(f"\nGraph Statistics:")
    print(f"  Nodes: {graph.number_of_nodes()}")
    print(f"  Edges: {graph.number_of_edges()}")
    
    # Ensure output directory exists
    os.makedirs(output_dir, exist_ok=True)
    
    # Generate filename
    center_lat = (north + south) / 2
    center_lon = (east + west) / 2
    timestamp = datetime.now().strftime("%Y%m%d")
    filename = f"bbox_{center_lat:.4f}_{center_lon:.4f}_{timestamp}"
    
    # Save GraphML
    graphml_path = os.path.join(output_dir, f"{filename}.graphml")
    ox.save_graphml(graph, graphml_path)
    print(f"\nSaved GraphML: {graphml_path}")
    
    return graphml_path


def download_for_point(
    lat: float,
    lon: float,
    radius_m: int,
    output_dir: str,
    network_type: str = "drive",
):
    """
    Download road network around a point.
    
    Args:
        lat: Center latitude
        lon: Center longitude
        radius_m: Radius in meters
        output_dir: Output directory
        network_type: Network type
    """
    try:
        import osmnx as ox
    except ImportError:
        print("ERROR: osmnx not installed. Run: pip install osmnx")
        return
    
    print(f"Downloading road network around ({lat}, {lon})...")
    print(f"  Radius: {radius_m}m")
    
    # Configure OSMnx
    ox.settings.log_console = True
    ox.settings.use_cache = True
    
    # Download graph
    try:
        graph = ox.graph_from_point(
            (lat, lon),
            dist=radius_m,
            network_type=network_type,
            simplify=True,
        )
    except Exception as e:
        print(f"ERROR: Failed to download graph: {e}")
        return
    
    # Statistics
    print(f"\nGraph Statistics:")
    print(f"  Nodes: {graph.number_of_nodes()}")
    print(f"  Edges: {graph.number_of_edges()}")
    
    # Ensure output directory exists
    os.makedirs(output_dir, exist_ok=True)
    
    # Generate filename
    timestamp = datetime.now().strftime("%Y%m%d")
    filename = f"point_{lat:.4f}_{lon:.4f}_{radius_m}m_{timestamp}"
    
    # Save GraphML
    graphml_path = os.path.join(output_dir, f"{filename}.graphml")
    ox.save_graphml(graph, graphml_path)
    print(f"\nSaved GraphML: {graphml_path}")
    
    return graphml_path


def main():
    parser = argparse.ArgumentParser(
        description="Download OpenStreetMap road network data"
    )
    
    subparsers = parser.add_subparsers(dest="command", required=True)
    
    # City command
    city_parser = subparsers.add_parser("city", help="Download by city name")
    city_parser.add_argument("name", help="City name (e.g., 'Jalgaon, Maharashtra, India')")
    city_parser.add_argument("-o", "--output", default="../osm-data/graph_cache",
                            help="Output directory")
    city_parser.add_argument("-n", "--network", default="drive",
                            choices=["drive", "walk", "bike", "all"],
                            help="Network type")
    
    # Bbox command
    bbox_parser = subparsers.add_parser("bbox", help="Download by bounding box")
    bbox_parser.add_argument("--north", type=float, required=True)
    bbox_parser.add_argument("--south", type=float, required=True)
    bbox_parser.add_argument("--east", type=float, required=True)
    bbox_parser.add_argument("--west", type=float, required=True)
    bbox_parser.add_argument("-o", "--output", default="../osm-data/graph_cache",
                            help="Output directory")
    bbox_parser.add_argument("-n", "--network", default="drive",
                            choices=["drive", "walk", "bike", "all"],
                            help="Network type")
    
    # Point command
    point_parser = subparsers.add_parser("point", help="Download around a point")
    point_parser.add_argument("--lat", type=float, required=True, help="Latitude")
    point_parser.add_argument("--lon", type=float, required=True, help="Longitude")
    point_parser.add_argument("-r", "--radius", type=int, default=5000,
                             help="Radius in meters")
    point_parser.add_argument("-o", "--output", default="../osm-data/graph_cache",
                             help="Output directory")
    point_parser.add_argument("-n", "--network", default="drive",
                             choices=["drive", "walk", "bike", "all"],
                             help="Network type")
    
    args = parser.parse_args()
    
    if args.command == "city":
        download_for_city(args.name, args.output, args.network)
    elif args.command == "bbox":
        download_for_bbox(
            args.north, args.south, args.east, args.west,
            args.output, args.network
        )
    elif args.command == "point":
        download_for_point(
            args.lat, args.lon, args.radius,
            args.output, args.network
        )


if __name__ == "__main__":
    main()
