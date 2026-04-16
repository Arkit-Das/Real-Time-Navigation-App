#!/usr/bin/env python3
"""
Build Graph Script

Processes downloaded OSM data and builds optimized routing graphs.
"""

import os
import argparse
import json
from datetime import datetime
from pathlib import Path


def build_graph(
    input_path: str,
    output_dir: str,
    simplify: bool = True,
    add_travel_times: bool = True,
):
    """
    Build optimized routing graph from GraphML file.
    
    Args:
        input_path: Path to input GraphML file
        output_dir: Output directory
        simplify: Whether to simplify the graph
        add_travel_times: Whether to add travel time estimates
    """
    try:
        import osmnx as ox
        import networkx as nx
    except ImportError:
        print("ERROR: osmnx and networkx required. Run: pip install osmnx networkx")
        return
    
    print(f"Loading graph from: {input_path}")
    
    if not os.path.exists(input_path):
        print(f"ERROR: File not found: {input_path}")
        return
    
    # Load graph
    graph = ox.load_graphml(input_path)
    
    print(f"Loaded graph:")
    print(f"  Nodes: {graph.number_of_nodes()}")
    print(f"  Edges: {graph.number_of_edges()}")
    
    # Simplify if requested
    if simplify:
        print("\nSimplifying graph...")
        graph = ox.simplify_graph(graph)
        print(f"After simplification:")
        print(f"  Nodes: {graph.number_of_nodes()}")
        print(f"  Edges: {graph.number_of_edges()}")
    
    # Add travel time estimates
    if add_travel_times:
        print("\nAdding travel time estimates...")
        graph = add_edge_travel_times(graph)
    
    # Validate graph
    print("\nValidating graph...")
    validation = validate_graph(graph)
    print(f"  Connected: {validation['is_connected']}")
    print(f"  Components: {validation['num_components']}")
    print(f"  Dead ends: {validation['dead_ends']}")
    
    # If not connected, extract largest component
    if not validation['is_connected']:
        print("\nExtracting largest connected component...")
        graph = extract_largest_component(graph)
        print(f"After extraction:")
        print(f"  Nodes: {graph.number_of_nodes()}")
        print(f"  Edges: {graph.number_of_edges()}")
    
    # Ensure output directory exists
    os.makedirs(output_dir, exist_ok=True)
    
    # Generate output filename
    input_name = Path(input_path).stem
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_name = f"{input_name}_optimized"
    
    # Save optimized graph
    output_path = os.path.join(output_dir, f"{output_name}.graphml")
    ox.save_graphml(graph, output_path)
    print(f"\nSaved optimized graph: {output_path}")
    
    # Save statistics
    stats = {
        "source_file": input_path,
        "output_file": output_path,
        "node_count": graph.number_of_nodes(),
        "edge_count": graph.number_of_edges(),
        "simplified": simplify,
        "travel_times_added": add_travel_times,
        "is_connected": True,
        "built_at": datetime.utcnow().isoformat() + "Z",
    }
    
    stats_path = os.path.join(output_dir, f"{output_name}_stats.json")
    with open(stats_path, "w") as f:
        json.dump(stats, f, indent=2)
    print(f"Saved statistics: {stats_path}")
    
    return output_path


def add_edge_travel_times(graph):
    """Add travel time estimates to edges."""
    import osmnx as ox
    
    # Add edge speeds based on highway type
    graph = ox.add_edge_speeds(graph)
    
    # Add travel times
    graph = ox.add_edge_travel_times(graph)
    
    return graph


def validate_graph(graph):
    """Validate graph connectivity and completeness."""
    import networkx as nx
    
    # Check connectivity
    undirected = graph.to_undirected()
    components = list(nx.connected_components(undirected))
    
    # Count dead ends
    dead_ends = sum(1 for node in graph.nodes if graph.degree(node) == 1)
    
    return {
        "is_connected": len(components) == 1,
        "num_components": len(components),
        "largest_component": len(max(components, key=len)) if components else 0,
        "dead_ends": dead_ends,
    }


def extract_largest_component(graph):
    """Extract the largest connected component."""
    import networkx as nx
    
    undirected = graph.to_undirected()
    components = list(nx.connected_components(undirected))
    
    if not components:
        return graph
    
    largest = max(components, key=len)
    return graph.subgraph(largest).copy()


def batch_build(input_dir: str, output_dir: str):
    """Build graphs for all GraphML files in a directory."""
    input_path = Path(input_dir)
    
    if not input_path.exists():
        print(f"ERROR: Directory not found: {input_dir}")
        return
    
    graphml_files = list(input_path.glob("*.graphml"))
    
    if not graphml_files:
        print(f"No GraphML files found in: {input_dir}")
        return
    
    print(f"Found {len(graphml_files)} GraphML files")
    
    for i, filepath in enumerate(graphml_files, 1):
        print(f"\n{'='*60}")
        print(f"Processing {i}/{len(graphml_files)}: {filepath.name}")
        print('='*60)
        
        build_graph(str(filepath), output_dir)
    
    print(f"\n{'='*60}")
    print("Batch processing complete!")


def main():
    parser = argparse.ArgumentParser(
        description="Build optimized routing graphs from OSM data"
    )
    
    subparsers = parser.add_subparsers(dest="command", required=True)
    
    # Single file command
    single_parser = subparsers.add_parser("single", help="Build single graph")
    single_parser.add_argument("input", help="Input GraphML file")
    single_parser.add_argument("-o", "--output", default="../osm-data/optimized",
                              help="Output directory")
    single_parser.add_argument("--no-simplify", action="store_true",
                              help="Skip simplification")
    single_parser.add_argument("--no-travel-times", action="store_true",
                              help="Skip travel time calculation")
    
    # Batch command
    batch_parser = subparsers.add_parser("batch", help="Build all graphs in directory")
    batch_parser.add_argument("input_dir", help="Input directory with GraphML files")
    batch_parser.add_argument("-o", "--output", default="../osm-data/optimized",
                             help="Output directory")
    
    # Stats command
    stats_parser = subparsers.add_parser("stats", help="Show graph statistics")
    stats_parser.add_argument("input", help="Input GraphML file")
    
    args = parser.parse_args()
    
    if args.command == "single":
        build_graph(
            args.input,
            args.output,
            simplify=not args.no_simplify,
            add_travel_times=not args.no_travel_times,
        )
    elif args.command == "batch":
        batch_build(args.input_dir, args.output)
    elif args.command == "stats":
        show_stats(args.input)


def show_stats(input_path: str):
    """Show statistics for a graph file."""
    try:
        import osmnx as ox
    except ImportError:
        print("ERROR: osmnx required. Run: pip install osmnx")
        return
    
    if not os.path.exists(input_path):
        print(f"ERROR: File not found: {input_path}")
        return
    
    print(f"Loading: {input_path}")
    graph = ox.load_graphml(input_path)
    
    validation = validate_graph(graph)
    
    print(f"\nGraph Statistics:")
    print(f"  Nodes: {graph.number_of_nodes()}")
    print(f"  Edges: {graph.number_of_edges()}")
    print(f"  Connected: {validation['is_connected']}")
    print(f"  Components: {validation['num_components']}")
    print(f"  Largest component: {validation['largest_component']}")
    print(f"  Dead ends: {validation['dead_ends']}")
    
    # Edge attributes
    sample_edge = list(graph.edges(data=True))[0] if graph.number_of_edges() > 0 else None
    if sample_edge:
        print(f"\nSample edge attributes:")
        for key, value in sample_edge[2].items():
            print(f"    {key}: {type(value).__name__}")


if __name__ == "__main__":
    main()
