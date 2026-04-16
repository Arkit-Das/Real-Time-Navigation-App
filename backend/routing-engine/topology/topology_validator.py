"""
Topology Validator Module

Validates road network graph topology for routing.
"""

from typing import Dict, List, Optional, Set, Tuple
from dataclasses import dataclass
from enum import Enum

import networkx as nx


class ValidationIssue(Enum):
    """Types of topology validation issues."""
    
    DISCONNECTED_COMPONENT = "disconnected_component"
    ISOLATED_NODE = "isolated_node"
    DEAD_END = "dead_end"
    MISSING_EDGE_DATA = "missing_edge_data"
    INVALID_GEOMETRY = "invalid_geometry"
    DUPLICATE_EDGE = "duplicate_edge"
    SELF_LOOP = "self_loop"


@dataclass
class ValidationResult:
    """Result of topology validation."""
    
    is_valid: bool
    issues: List[Dict]
    statistics: Dict
    warnings: List[str]


class TopologyValidator:
    """
    Validator for road network graph topology.
    
    Ensures graphs are suitable for routing by checking:
    - Connectivity
    - Edge completeness
    - Geometric validity
    - Data consistency
    """
    
    def __init__(
        self,
        required_edge_attrs: Optional[List[str]] = None,
        min_component_size: int = 10,
    ):
        """
        Initialize topology validator.
        
        Args:
            required_edge_attrs: Required edge attributes
            min_component_size: Minimum nodes for a valid component
        """
        self.required_edge_attrs = required_edge_attrs or ['length']
        self.min_component_size = min_component_size
    
    def validate(
        self,
        graph: nx.MultiDiGraph,
        fix_issues: bool = False,
    ) -> ValidationResult:
        """
        Validate graph topology.
        
        Args:
            graph: NetworkX graph to validate
            fix_issues: Whether to attempt to fix issues
        
        Returns:
            ValidationResult with issues and statistics
        """
        issues = []
        warnings = []
        
        # Check connectivity
        connectivity_issues = self._check_connectivity(graph)
        issues.extend(connectivity_issues)
        
        # Check for isolated nodes
        isolated_issues = self._check_isolated_nodes(graph)
        issues.extend(isolated_issues)
        
        # Check edge data
        edge_issues = self._check_edge_data(graph)
        issues.extend(edge_issues)
        
        # Check for self-loops
        loop_issues = self._check_self_loops(graph)
        issues.extend(loop_issues)
        
        # Gather statistics
        statistics = self._gather_statistics(graph)
        
        # Generate warnings
        if statistics['num_components'] > 1:
            warnings.append(
                f"Graph has {statistics['num_components']} disconnected components"
            )
        
        if statistics['dead_end_ratio'] > 0.1:
            warnings.append(
                f"High dead-end ratio: {statistics['dead_end_ratio']:.1%}"
            )
        
        is_valid = len([i for i in issues if i['severity'] == 'error']) == 0
        
        return ValidationResult(
            is_valid=is_valid,
            issues=issues,
            statistics=statistics,
            warnings=warnings,
        )
    
    def get_largest_component(
        self,
        graph: nx.MultiDiGraph,
    ) -> nx.MultiDiGraph:
        """
        Extract the largest connected component.
        
        Args:
            graph: NetworkX graph
        
        Returns:
            Subgraph containing only the largest component
        """
        # Convert to undirected for component analysis
        undirected = graph.to_undirected()
        
        # Find largest component
        components = list(nx.connected_components(undirected))
        if not components:
            return graph
        
        largest = max(components, key=len)
        
        # Extract subgraph
        return graph.subgraph(largest).copy()
    
    def cleanup_graph(
        self,
        graph: nx.MultiDiGraph,
    ) -> Tuple[nx.MultiDiGraph, Dict]:
        """
        Clean up common topology issues.
        
        Args:
            graph: NetworkX graph
        
        Returns:
            Tuple of (cleaned graph, cleanup report)
        """
        G = graph.copy()
        report = {
            'removed_nodes': 0,
            'removed_edges': 0,
            'fixed_attributes': 0,
        }
        
        # Remove isolated nodes
        isolated = list(nx.isolates(G))
        G.remove_nodes_from(isolated)
        report['removed_nodes'] = len(isolated)
        
        # Remove self-loops
        self_loops = list(nx.selfloop_edges(G))
        G.remove_edges_from(self_loops)
        report['removed_edges'] = len(self_loops)
        
        # Fix missing edge attributes
        for u, v, key, data in G.edges(keys=True, data=True):
            for attr in self.required_edge_attrs:
                if attr not in data:
                    if attr == 'length':
                        # Estimate length from coordinates
                        length = self._estimate_edge_length(G, u, v)
                        G[u][v][key]['length'] = length
                        report['fixed_attributes'] += 1
        
        return G, report
    
    def check_route_validity(
        self,
        graph: nx.MultiDiGraph,
        start_node: int,
        end_node: int,
    ) -> Dict:
        """
        Check if a route between two nodes is possible.
        
        Args:
            graph: NetworkX graph
            start_node: Starting node ID
            end_node: Ending node ID
        
        Returns:
            Dictionary with validity info
        """
        result = {
            'is_valid': False,
            'reason': None,
            'start_exists': start_node in graph.nodes,
            'end_exists': end_node in graph.nodes,
            'path_exists': False,
        }
        
        if not result['start_exists']:
            result['reason'] = f"Start node {start_node} not in graph"
            return result
        
        if not result['end_exists']:
            result['reason'] = f"End node {end_node} not in graph"
            return result
        
        # Check if path exists
        try:
            nx.shortest_path(graph, start_node, end_node)
            result['path_exists'] = True
            result['is_valid'] = True
        except nx.NetworkXNoPath:
            result['reason'] = "No path exists between start and end"
        except nx.NodeNotFound as e:
            result['reason'] = str(e)
        
        return result
    
    def _check_connectivity(
        self,
        graph: nx.MultiDiGraph,
    ) -> List[Dict]:
        """Check graph connectivity."""
        issues = []
        
        undirected = graph.to_undirected()
        components = list(nx.connected_components(undirected))
        
        if len(components) > 1:
            # Sort by size
            components.sort(key=len, reverse=True)
            
            for i, comp in enumerate(components[1:], 2):
                if len(comp) < self.min_component_size:
                    issues.append({
                        'type': ValidationIssue.DISCONNECTED_COMPONENT.value,
                        'severity': 'warning',
                        'message': f"Small disconnected component {i} with {len(comp)} nodes",
                        'affected_nodes': list(comp)[:10],  # Limit for readability
                    })
        
        return issues
    
    def _check_isolated_nodes(
        self,
        graph: nx.MultiDiGraph,
    ) -> List[Dict]:
        """Check for isolated nodes."""
        issues = []
        
        isolated = list(nx.isolates(graph))
        if isolated:
            issues.append({
                'type': ValidationIssue.ISOLATED_NODE.value,
                'severity': 'warning',
                'message': f"Found {len(isolated)} isolated nodes",
                'affected_nodes': isolated[:20],
            })
        
        return issues
    
    def _check_edge_data(
        self,
        graph: nx.MultiDiGraph,
    ) -> List[Dict]:
        """Check for missing edge data."""
        issues = []
        
        missing_counts = {attr: 0 for attr in self.required_edge_attrs}
        
        for u, v, data in graph.edges(data=True):
            for attr in self.required_edge_attrs:
                if attr not in data:
                    missing_counts[attr] += 1
        
        for attr, count in missing_counts.items():
            if count > 0:
                issues.append({
                    'type': ValidationIssue.MISSING_EDGE_DATA.value,
                    'severity': 'warning',
                    'message': f"Missing '{attr}' attribute on {count} edges",
                    'attribute': attr,
                    'count': count,
                })
        
        return issues
    
    def _check_self_loops(
        self,
        graph: nx.MultiDiGraph,
    ) -> List[Dict]:
        """Check for self-loops."""
        issues = []
        
        self_loops = list(nx.selfloop_edges(graph))
        if self_loops:
            issues.append({
                'type': ValidationIssue.SELF_LOOP.value,
                'severity': 'info',
                'message': f"Found {len(self_loops)} self-loops",
                'count': len(self_loops),
            })
        
        return issues
    
    def _gather_statistics(
        self,
        graph: nx.MultiDiGraph,
    ) -> Dict:
        """Gather graph statistics."""
        undirected = graph.to_undirected()
        components = list(nx.connected_components(undirected))
        
        # Count dead ends (nodes with degree 1)
        dead_ends = sum(1 for node in graph.nodes if graph.degree(node) == 1)
        
        return {
            'num_nodes': graph.number_of_nodes(),
            'num_edges': graph.number_of_edges(),
            'num_components': len(components),
            'largest_component_size': len(max(components, key=len)) if components else 0,
            'dead_ends': dead_ends,
            'dead_end_ratio': dead_ends / graph.number_of_nodes() if graph.number_of_nodes() > 0 else 0,
            'avg_degree': sum(dict(graph.degree()).values()) / graph.number_of_nodes() if graph.number_of_nodes() > 0 else 0,
            'isolated_nodes': len(list(nx.isolates(graph))),
        }
    
    def _estimate_edge_length(
        self,
        graph: nx.MultiDiGraph,
        u: int,
        v: int,
    ) -> float:
        """Estimate edge length from coordinates using Haversine."""
        import math
        
        node_u = graph.nodes.get(u, {})
        node_v = graph.nodes.get(v, {})
        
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
        return c * 6371000
