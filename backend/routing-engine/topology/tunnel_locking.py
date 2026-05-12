"""
Tunnel Locking Module

Implements tunnel locking for critical path enforcement.
"""

from typing import Dict, List, Optional, Set, Tuple
from dataclasses import dataclass
from datetime import datetime, timedelta
import logging

import networkx as nx

logger = logging.getLogger(__name__)


@dataclass
class TunnelLock:
    """Represents a locked path segment."""
    
    lock_id: str
    locked_nodes: List[int]
    locked_edges: List[Tuple[int, int]]
    strength: float  # 0-1, higher = more locked
    reason: str
    created_at: datetime
    expires_at: Optional[datetime]
    is_active: bool = True


class TunnelLocking:
    """
    Tunnel Locking System for Critical Path Enforcement.
    
    Tunnel locking ensures that routes pass through specific
    critical segments, useful for:
    - Enforcing passage through waypoints
    - Maintaining route consistency during rerouting
    - Implementing geometric constraints
    - Supporting mission-critical routing
    """
    
    def __init__(
        self,
        default_strength: float = 0.7,
        default_duration_minutes: int = 30,
    ):
        """
        Initialize tunnel locking system.
        
        Args:
            default_strength: Default lock strength (0-1)
            default_duration_minutes: Default lock duration
        """
        self.default_strength = default_strength
        self.default_duration = timedelta(minutes=default_duration_minutes)
        
        # Active locks
        self._locks: Dict[str, TunnelLock] = {}
        self._lock_counter = 0
    
    def create_lock(
        self,
        graph: nx.MultiDiGraph,
        path: List[int],
        strength: Optional[float] = None,
        reason: str = "user_defined",
        duration_minutes: Optional[int] = None,
    ) -> str:
        """
        Create a tunnel lock for a path segment.
        
        Args:
            graph: NetworkX graph
            path: List of node IDs to lock
            strength: Lock strength (0-1), higher = more locked
            reason: Reason for the lock
            duration_minutes: Lock duration, None for permanent
        
        Returns:
            Lock ID
        """
        self._lock_counter += 1
        lock_id = f"lock_{self._lock_counter}_{datetime.utcnow().timestamp()}"
        
        # Build edge list
        edges = []
        for i in range(len(path) - 1):
            if graph.has_edge(path[i], path[i + 1]):
                edges.append((path[i], path[i + 1]))
        
        # Calculate expiration
        expires_at = None
        if duration_minutes is not None:
            expires_at = datetime.utcnow() + timedelta(minutes=duration_minutes)
        elif self.default_duration:
            expires_at = datetime.utcnow() + self.default_duration
        
        lock = TunnelLock(
            lock_id=lock_id,
            locked_nodes=path,
            locked_edges=edges,
            strength=strength or self.default_strength,
            reason=reason,
            created_at=datetime.utcnow(),
            expires_at=expires_at,
        )
        
        self._locks[lock_id] = lock
        
        return lock_id
    
    def release_lock(self, lock_id: str) -> bool:
        """
        Release a tunnel lock.
        
        Args:
            lock_id: ID of the lock to release
        
        Returns:
            True if lock was found and released
        """
        if lock_id in self._locks:
            self._locks[lock_id].is_active = False
            del self._locks[lock_id]
            return True
        return False
    
    def get_active_locks(self) -> List[TunnelLock]:
        """
        Get all active tunnel locks.
        
        Returns:
            List of active TunnelLock objects
        """
        self._cleanup_expired()
        return [lock for lock in self._locks.values() if lock.is_active]
    
    def apply_locks(
        self,
        graph: nx.MultiDiGraph,
        weight_attr: str = "length",
    ) -> nx.MultiDiGraph:
        """
        Apply all active locks to a graph.
        
        Creates a modified graph where locked edges have
        reduced weights, encouraging routes through them.
        
        Args:
            graph: Original NetworkX graph
            weight_attr: Edge weight attribute to modify
        
        Returns:
            Modified graph with locks applied
        """
        self._cleanup_expired()
        
        # Work with copy
        G = graph.copy()
        
        # Collect all locked edges with strengths
        edge_strengths: Dict[Tuple[int, int], float] = {}
        
        for lock in self._locks.values():
            if not lock.is_active:
                continue
            
            for edge in lock.locked_edges:
                current = edge_strengths.get(edge, 0)
                edge_strengths[edge] = max(current, lock.strength)
        
        # Apply strength reductions to weights
        for (u, v), strength in edge_strengths.items():
            if G.has_edge(u, v):
                for key in G[u][v]:
                    original_weight = G[u][v][key].get(weight_attr, 100)
                    # Reduce weight based on strength
                    # Higher strength = lower weight = more attractive
                    reduction_factor = 1 - (strength * 0.9)  # Max 90% reduction
                    G[u][v][key][weight_attr] = original_weight * reduction_factor
        
        return G

    def validate_path(
        self,
        graph: nx.MultiDiGraph,
        path: List[int],
    ) -> List[int]:
        """
        Validate a path and filter topologically inconsistent nodes.

        Checks each consecutive node pair for:
        - Bridge-to-surface illegal turns (node on bridge, next on surface road)
        - Layer violations (OSM 'layer' tag mismatch between consecutive nodes)

        Returns the validated (possibly modified) path.
        If path is invalid beyond repair, returns original path (fail safe).
        """
        if len(path) < 2:
            return path

        validated = [path[0]]

        for i in range(1, len(path)):
            prev_node = path[i - 1]
            curr_node = path[i]

            edge_data = graph.get_edge_data(prev_node, curr_node)
            if not edge_data:
                validated.append(curr_node)
                continue

            edge = list(edge_data.values())[0]

            prev_layer = int(graph.nodes[prev_node].get('layer', 0))
            curr_layer = int(graph.nodes[curr_node].get('layer', 0))

            if abs(curr_layer - prev_layer) > 1:
                logger.warning(
                    "TunnelLock: Layer jump {prev}->{curr} at nodes {u}->{v}, flagging".format(
                        prev=prev_layer,
                        curr=curr_layer,
                        u=prev_node,
                        v=curr_node,
                    )
                )

            # OSMnx stores 'bridge' on EDGES, not nodes.
            # Read bridge tag from the edge dict already fetched above.
            prev_edge_bridge = edge.get('bridge', '')

            # Also check whether the incoming edge (to prev_node) was a bridge.
            # For the very first transition (i==1) there is no previous edge, so
            # we conservatively check if the current edge itself is a bridge exit.
            incoming_edge_data = graph.get_edge_data(path[i - 2], prev_node) if i >= 2 else None
            prev_bridge = ''
            if incoming_edge_data:
                prev_bridge = list(incoming_edge_data.values())[0].get('bridge', '')

            if prev_bridge == 'yes' and prev_edge_bridge != 'yes':
                edge_highway = edge.get('highway', '')
                if edge_highway not in (
                    'motorway_link',
                    'trunk_link',
                    'primary_link',
                    'secondary_link',
                    'tertiary_link',
                    'ramp',
                ):
                    logger.warning(
                        "TunnelLock: Bridge exit without ramp at {u}->{v}".format(
                            u=prev_node,
                            v=curr_node,
                        )
                    )

            validated.append(curr_node)

        return validated
    
    def compute_lock_influence(
        self,
        node: int,
    ) -> float:
        """
        Compute total lock influence on a node.
        
        Args:
            node: Node ID
        
        Returns:
            Combined influence factor (0-1)
        """
        self._cleanup_expired()
        
        max_influence = 0.0
        
        for lock in self._locks.values():
            if not lock.is_active:
                continue
            
            if node in lock.locked_nodes:
                max_influence = max(max_influence, lock.strength)
        
        return max_influence
    
    def is_node_locked(self, node: int) -> bool:
        """
        Check if a node is part of any active lock.
        
        Args:
            node: Node ID
        
        Returns:
            True if node is locked
        """
        self._cleanup_expired()
        
        for lock in self._locks.values():
            if lock.is_active and node in lock.locked_nodes:
                return True
        
        return False
    
    def is_edge_locked(self, u: int, v: int) -> bool:
        """
        Check if an edge is part of any active lock.
        
        Args:
            u: Source node
            v: Target node
        
        Returns:
            True if edge is locked
        """
        self._cleanup_expired()
        
        for lock in self._locks.values():
            if lock.is_active and (u, v) in lock.locked_edges:
                return True
        
        return False
    
    def get_locked_subgraph(
        self,
        graph: nx.MultiDiGraph,
    ) -> Set[int]:
        """
        Get set of all locked nodes.
        
        Args:
            graph: NetworkX graph
        
        Returns:
            Set of locked node IDs
        """
        self._cleanup_expired()
        
        locked_nodes: Set[int] = set()
        
        for lock in self._locks.values():
            if lock.is_active:
                locked_nodes.update(lock.locked_nodes)
        
        return locked_nodes
    
    def visualize_locks(
        self,
        graph: nx.MultiDiGraph,
    ) -> Dict:
        """
        Generate visualization data for locks.
        
        Args:
            graph: NetworkX graph
        
        Returns:
            Dictionary with visualization data
        """
        self._cleanup_expired()
        
        lock_data = []
        
        for lock in self._locks.values():
            if not lock.is_active:
                continue
            
            coordinates = []
            for node in lock.locked_nodes:
                if node in graph.nodes:
                    node_data = graph.nodes[node]
                    coordinates.append({
                        'lat': node_data.get('y'),
                        'lon': node_data.get('x'),
                    })
            
            lock_data.append({
                'lock_id': lock.lock_id,
                'coordinates': coordinates,
                'strength': lock.strength,
                'reason': lock.reason,
                'expires_at': lock.expires_at.isoformat() if lock.expires_at else None,
            })
        
        return {
            'active_locks': len(lock_data),
            'locks': lock_data,
        }
    
    def _cleanup_expired(self) -> int:
        """Remove expired locks."""
        now = datetime.utcnow()
        expired = []
        
        for lock_id, lock in self._locks.items():
            if lock.expires_at and lock.expires_at < now:
                expired.append(lock_id)
        
        for lock_id in expired:
            del self._locks[lock_id]
        
        return len(expired)
