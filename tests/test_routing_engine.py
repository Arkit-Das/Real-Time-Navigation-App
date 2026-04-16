"""
Test Routing Engine

Unit tests for the routing engine modules.
"""

import pytest
import sys
import os

# Add parent directories to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend', 'routing-engine'))


class TestCoordinateUtils:
    """Tests for coordinate utility functions."""
    
    def test_haversine_distance(self):
        """Test Haversine distance calculation."""
        from utils.coordinate_utils import haversine_distance
        
        # Test with known distance (approximately 111km between 1 degree lat)
        distance = haversine_distance(0, 0, 1, 0)
        assert 110000 < distance < 112000  # ~111km
        
        # Same point should be 0 distance
        distance = haversine_distance(21.0077, 75.5626, 21.0077, 75.5626)
        assert distance == 0
    
    def test_bearing(self):
        """Test bearing calculation."""
        from utils.coordinate_utils import bearing
        
        # Due north should be 0 degrees
        b = bearing(0, 0, 1, 0)
        assert 0 <= b <= 1  # Allow small floating point error
        
        # Due east should be 90 degrees
        b = bearing(0, 0, 0, 1)
        assert 89 <= b <= 91
    
    def test_polyline_length(self):
        """Test polyline length calculation."""
        from utils.coordinate_utils import polyline_length
        
        # Single point should be 0
        length = polyline_length([[21.0, 75.0]])
        assert length == 0
        
        # Two points
        length = polyline_length([[21.0, 75.0], [21.001, 75.0]])
        assert length > 0
    
    def test_bounding_box(self):
        """Test bounding box calculation."""
        from utils.coordinate_utils import bounding_box
        
        coords = [[21.0, 75.0], [21.1, 75.1], [21.05, 75.05]]
        bbox = bounding_box(coords)
        
        assert bbox[0] == 21.0    # min_lat
        assert bbox[1] == 75.0    # min_lon
        assert bbox[2] == 21.1    # max_lat
        assert bbox[3] == 75.1    # max_lon
    
    def test_encode_decode_polyline(self):
        """Test polyline encoding and decoding."""
        from utils.coordinate_utils import encode_polyline, decode_polyline
        
        coords = [[21.0077, 75.5626], [21.0100, 75.5700]]
        
        encoded = encode_polyline(coords)
        assert isinstance(encoded, str)
        assert len(encoded) > 0
        
        decoded = decode_polyline(encoded)
        assert len(decoded) == len(coords)
        
        # Check coordinates match (with precision tolerance)
        for original, decoded_coord in zip(coords, decoded):
            assert abs(original[0] - decoded_coord[0]) < 0.0001
            assert abs(original[1] - decoded_coord[1]) < 0.0001


class TestPenaltyModel:
    """Tests for the penalty model."""
    
    def test_penalty_config(self):
        """Test penalty configuration."""
        from routing.penalty_model import PenaltyModel, PenaltyType
        
        model = PenaltyModel()
        
        # Check default configs exist
        assert PenaltyType.TRAFFIC in model.configs
        assert PenaltyType.ROAD_TYPE in model.configs
        
        # Test setting weight
        model.set_penalty_weight(PenaltyType.TRAFFIC, 3.0)
        assert model.configs[PenaltyType.TRAFFIC].weight == 3.0
    
    def test_compute_edge_penalty(self):
        """Test edge penalty computation."""
        from routing.penalty_model import PenaltyModel
        
        model = PenaltyModel()
        
        edge = (1, 2)
        edge_data = {'highway': 'primary', 'length': 100}
        
        penalty = model.compute_edge_penalty(edge, edge_data)
        
        assert penalty.multiplier >= 1.0
        assert isinstance(penalty.components, dict)


class TestShortestPath:
    """Tests for shortest path routing."""
    
    @pytest.fixture
    def sample_graph(self):
        """Create a sample graph for testing."""
        import networkx as nx
        
        G = nx.MultiDiGraph()
        
        # Add nodes with coordinates
        G.add_node(1, y=21.000, x=75.000)
        G.add_node(2, y=21.001, x=75.001)
        G.add_node(3, y=21.002, x=75.000)
        G.add_node(4, y=21.001, x=75.002)
        
        # Add edges with length
        G.add_edge(1, 2, length=150)
        G.add_edge(2, 3, length=150)
        G.add_edge(1, 3, length=400)  # Longer direct path
        G.add_edge(2, 4, length=150)
        G.add_edge(3, 4, length=200)
        
        return G
    
    def test_shortest_path(self, sample_graph):
        """Test basic shortest path computation."""
        from routing.shortest_path import ShortestPathRouter
        
        router = ShortestPathRouter(weight="length")
        
        path, weight = router.shortest_path(sample_graph, 1, 3)
        
        assert path == [1, 2, 3]  # Should go via node 2
        assert weight == 300  # 150 + 150
    
    def test_astar_path(self, sample_graph):
        """Test A* path computation."""
        from routing.shortest_path import ShortestPathRouter
        
        router = ShortestPathRouter(weight="length")
        
        path, weight = router.astar_path(sample_graph, 1, 4)
        
        assert path[0] == 1
        assert path[-1] == 4
        assert weight > 0
    
    def test_no_path(self, sample_graph):
        """Test handling of no path."""
        import networkx as nx
        from routing.shortest_path import ShortestPathRouter
        
        # Add isolated node
        sample_graph.add_node(5, y=22.0, x=76.0)
        
        router = ShortestPathRouter()
        
        with pytest.raises(nx.NetworkXNoPath):
            router.shortest_path(sample_graph, 1, 5)


class TestTunnelLocking:
    """Tests for tunnel locking system."""
    
    @pytest.fixture
    def sample_graph(self):
        """Create a sample graph for testing."""
        import networkx as nx
        
        G = nx.MultiDiGraph()
        
        for i in range(1, 6):
            G.add_node(i, y=21.0 + i * 0.001, x=75.0)
        
        G.add_edge(1, 2, length=100)
        G.add_edge(2, 3, length=100)
        G.add_edge(3, 4, length=100)
        G.add_edge(4, 5, length=100)
        
        return G
    
    def test_create_lock(self, sample_graph):
        """Test creating a tunnel lock."""
        from topology.tunnel_locking import TunnelLocking
        
        locking = TunnelLocking()
        
        path = [2, 3, 4]
        lock_id = locking.create_lock(sample_graph, path, strength=0.8)
        
        assert lock_id is not None
        assert locking.is_node_locked(3)
        assert not locking.is_node_locked(1)
    
    def test_release_lock(self, sample_graph):
        """Test releasing a tunnel lock."""
        from topology.tunnel_locking import TunnelLocking
        
        locking = TunnelLocking()
        
        path = [2, 3]
        lock_id = locking.create_lock(sample_graph, path)
        
        assert locking.is_node_locked(2)
        
        released = locking.release_lock(lock_id)
        assert released
        assert not locking.is_node_locked(2)
    
    def test_apply_locks(self, sample_graph):
        """Test applying locks to graph."""
        from topology.tunnel_locking import TunnelLocking
        
        locking = TunnelLocking()
        
        path = [2, 3]
        locking.create_lock(sample_graph, path, strength=0.5)
        
        modified = locking.apply_locks(sample_graph)
        
        # Locked edge should have reduced weight
        original_weight = sample_graph[2][3][0]['length']
        modified_weight = modified[2][3][0]['length']
        
        assert modified_weight < original_weight


class TestTopologyValidator:
    """Tests for topology validation."""
    
    @pytest.fixture
    def sample_graph(self):
        """Create a sample graph for testing."""
        import networkx as nx
        
        G = nx.MultiDiGraph()
        
        # Connected component
        for i in range(1, 6):
            G.add_node(i, y=21.0 + i * 0.001, x=75.0)
        
        G.add_edge(1, 2, length=100)
        G.add_edge(2, 3, length=100)
        G.add_edge(3, 4, length=100)
        G.add_edge(4, 5, length=100)
        G.add_edge(5, 1, length=100)  # Make it connected
        
        return G
    
    def test_validate_connected_graph(self, sample_graph):
        """Test validation of connected graph."""
        from topology.topology_validator import TopologyValidator
        
        validator = TopologyValidator()
        result = validator.validate(sample_graph)
        
        assert result.is_valid
        assert result.statistics['num_components'] == 1
    
    def test_validate_disconnected_graph(self, sample_graph):
        """Test validation of disconnected graph."""
        from topology.topology_validator import TopologyValidator
        
        # Add isolated nodes
        sample_graph.add_node(10, y=22.0, x=76.0)
        sample_graph.add_node(11, y=22.1, x=76.0)
        
        validator = TopologyValidator()
        result = validator.validate(sample_graph)
        
        assert result.statistics['num_components'] > 1
    
    def test_check_route_validity(self, sample_graph):
        """Test route validity checking."""
        from topology.topology_validator import TopologyValidator
        
        validator = TopologyValidator()
        
        # Valid route
        result = validator.check_route_validity(sample_graph, 1, 5)
        assert result['is_valid']
        
        # Invalid route (node doesn't exist)
        result = validator.check_route_validity(sample_graph, 1, 100)
        assert not result['is_valid']


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
