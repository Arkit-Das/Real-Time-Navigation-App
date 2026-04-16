"""
Topology Service

Provides topology validation and road network analysis.
"""

from typing import Any

from app.utils.logger import get_logger

logger = get_logger(__name__)


class TopologyService:
    """
    Service for road network topology operations.
    
    Handles topology validation, connectivity analysis,
    and network integrity checks.
    """
    
    def __init__(self):
        """Initialize topology service."""
        pass
    
    def validate_connectivity(
        self,
        graph,
        start_node,
        end_node,
    ) -> bool:
        """
        Check if there is a valid path between two nodes.
        
        Args:
            graph: NetworkX graph
            start_node: Starting node ID
            end_node: Ending node ID
        
        Returns:
            True if path exists, False otherwise
        """
        try:
            import networkx as nx
            return nx.has_path(graph, start_node, end_node)
        except Exception as e:
            logger.error(f"Connectivity check failed: {e}")
            return False
    
    def find_disconnected_components(
        self,
        graph,
    ) -> list[set]:
        """
        Find disconnected components in the graph.
        
        Args:
            graph: NetworkX graph
        
        Returns:
            List of node sets for each component
        """
        try:
            import networkx as nx
            
            if graph.is_directed():
                components = list(nx.weakly_connected_components(graph))
            else:
                components = list(nx.connected_components(graph))
            
            return components
        except Exception as e:
            logger.error(f"Component analysis failed: {e}")
            return []
    
    def validate_graph_integrity(
        self,
        graph,
    ) -> dict[str, Any]:
        """
        Validate overall graph integrity.
        
        Args:
            graph: NetworkX graph
        
        Returns:
            Validation report dict
        """
        report = {
            'valid': True,
            'issues': [],
            'statistics': {},
        }
        
        try:
            import networkx as nx
            
            # Node count
            node_count = graph.number_of_nodes()
            edge_count = graph.number_of_edges()
            
            report['statistics'] = {
                'nodes': node_count,
                'edges': edge_count,
            }
            
            # Check for isolated nodes
            isolated = list(nx.isolates(graph))
            if isolated:
                report['issues'].append({
                    'type': 'isolated_nodes',
                    'count': len(isolated),
                    'severity': 'warning',
                })
            
            # Check connectivity
            components = self.find_disconnected_components(graph)
            if len(components) > 1:
                report['issues'].append({
                    'type': 'disconnected_graph',
                    'component_count': len(components),
                    'severity': 'warning',
                })
            
            # Check for nodes without coordinates
            missing_coords = 0
            for node, data in graph.nodes(data=True):
                if 'x' not in data or 'y' not in data:
                    missing_coords += 1
            
            if missing_coords:
                report['issues'].append({
                    'type': 'missing_coordinates',
                    'count': missing_coords,
                    'severity': 'error',
                })
                report['valid'] = False
            
        except Exception as e:
            logger.error(f"Graph validation failed: {e}")
            report['valid'] = False
            report['issues'].append({
                'type': 'validation_error',
                'message': str(e),
                'severity': 'error',
            })
        
        return report
    
    def simplify_graph(
        self,
        graph,
        tolerance: float = 0.0001,
    ):
        """
        Simplify graph by removing unnecessary nodes.
        
        Args:
            graph: NetworkX graph
            tolerance: Coordinate tolerance for simplification
        
        Returns:
            Simplified graph
        """
        try:
            import osmnx as ox
            return ox.simplify_graph(graph)
        except Exception as e:
            logger.warning(f"Graph simplification failed: {e}")
            return graph
