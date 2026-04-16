"""
Graph Cache Module

Manages caching of road network graphs for efficient access.
"""

import os
import json
from typing import Optional, Dict, Any
from datetime import datetime, timedelta

import networkx as nx


class GraphCache:
    """
    Cache manager for road network graphs.
    
    Provides efficient access to frequently used graphs
    with memory and disk caching strategies.
    """
    
    def __init__(
        self,
        cache_dir: str = "../../../osm-data/graph_cache",
        max_memory_graphs: int = 5,
        max_cache_age_days: int = 30,
    ):
        """
        Initialize graph cache.
        
        Args:
            cache_dir: Directory for cached graph files
            max_memory_graphs: Maximum graphs to keep in memory
            max_cache_age_days: Maximum age of cached files in days
        """
        self.cache_dir = os.path.abspath(cache_dir)
        self.max_memory_graphs = max_memory_graphs
        self.max_cache_age_days = max_cache_age_days
        
        # In-memory cache with LRU tracking
        self._memory_cache: Dict[str, nx.MultiDiGraph] = {}
        self._access_order: list[str] = []
        
        # Ensure cache directory exists
        os.makedirs(self.cache_dir, exist_ok=True)
    
    def get(self, cache_key: str) -> Optional[nx.MultiDiGraph]:
        """
        Get a graph from cache.
        
        Args:
            cache_key: Cache key for the graph
        
        Returns:
            Cached graph or None if not found
        """
        # Check memory cache first
        if cache_key in self._memory_cache:
            self._update_access_order(cache_key)
            return self._memory_cache[cache_key]
        
        # Check disk cache
        graph = self._load_from_disk(cache_key)
        if graph:
            self._add_to_memory_cache(cache_key, graph)
            return graph
        
        return None
    
    def put(
        self,
        cache_key: str,
        graph: nx.MultiDiGraph,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Store a graph in cache.
        
        Args:
            cache_key: Cache key for the graph
            graph: NetworkX graph to cache
            metadata: Optional metadata to store with the graph
        """
        # Add to memory cache
        self._add_to_memory_cache(cache_key, graph)
        
        # Save to disk
        self._save_to_disk(cache_key, graph, metadata)
    
    def invalidate(self, cache_key: str) -> bool:
        """
        Remove a graph from cache.
        
        Args:
            cache_key: Cache key to invalidate
        
        Returns:
            True if graph was found and removed
        """
        removed = False
        
        # Remove from memory
        if cache_key in self._memory_cache:
            del self._memory_cache[cache_key]
            if cache_key in self._access_order:
                self._access_order.remove(cache_key)
            removed = True
        
        # Remove from disk
        file_path = self._get_file_path(cache_key)
        if os.path.exists(file_path):
            os.remove(file_path)
            removed = True
        
        # Remove metadata
        metadata_path = self._get_metadata_path(cache_key)
        if os.path.exists(metadata_path):
            os.remove(metadata_path)
        
        return removed
    
    def clear_memory(self) -> int:
        """
        Clear all graphs from memory cache.
        
        Returns:
            Number of graphs cleared
        """
        count = len(self._memory_cache)
        self._memory_cache.clear()
        self._access_order.clear()
        return count
    
    def cleanup_old_caches(self) -> int:
        """
        Remove cache files older than max_cache_age_days.
        
        Returns:
            Number of files removed
        """
        removed = 0
        cutoff = datetime.utcnow() - timedelta(days=self.max_cache_age_days)
        
        for filename in os.listdir(self.cache_dir):
            if not filename.endswith('.graphml'):
                continue
            
            file_path = os.path.join(self.cache_dir, filename)
            file_time = datetime.fromtimestamp(os.path.getmtime(file_path))
            
            if file_time < cutoff:
                os.remove(file_path)
                
                # Also remove metadata
                metadata_path = file_path.replace('.graphml', '_metadata.json')
                if os.path.exists(metadata_path):
                    os.remove(metadata_path)
                
                removed += 1
        
        return removed
    
    def list_cached_graphs(self) -> list[Dict[str, Any]]:
        """
        List all cached graphs with their metadata.
        
        Returns:
            List of cache info dictionaries
        """
        cached = []
        
        for filename in os.listdir(self.cache_dir):
            if not filename.endswith('.graphml'):
                continue
            
            cache_key = filename.replace('.graphml', '')
            file_path = os.path.join(self.cache_dir, filename)
            
            info = {
                'cache_key': cache_key,
                'file_path': file_path,
                'file_size_mb': os.path.getsize(file_path) / (1024 * 1024),
                'modified_at': datetime.fromtimestamp(
                    os.path.getmtime(file_path)
                ).isoformat(),
                'in_memory': cache_key in self._memory_cache,
            }
            
            # Load metadata if available
            metadata_path = self._get_metadata_path(cache_key)
            if os.path.exists(metadata_path):
                with open(metadata_path, 'r') as f:
                    info['metadata'] = json.load(f)
            
            cached.append(info)
        
        return cached
    
    def _add_to_memory_cache(
        self,
        cache_key: str,
        graph: nx.MultiDiGraph,
    ) -> None:
        """Add graph to memory cache, evicting if necessary."""
        # Evict oldest if at capacity
        while len(self._memory_cache) >= self.max_memory_graphs:
            oldest_key = self._access_order.pop(0)
            if oldest_key in self._memory_cache:
                del self._memory_cache[oldest_key]
        
        self._memory_cache[cache_key] = graph
        self._update_access_order(cache_key)
    
    def _update_access_order(self, cache_key: str) -> None:
        """Update LRU access order."""
        if cache_key in self._access_order:
            self._access_order.remove(cache_key)
        self._access_order.append(cache_key)
    
    def _get_file_path(self, cache_key: str) -> str:
        """Get file path for a cache key."""
        return os.path.join(self.cache_dir, f"{cache_key}.graphml")
    
    def _get_metadata_path(self, cache_key: str) -> str:
        """Get metadata file path for a cache key."""
        return os.path.join(self.cache_dir, f"{cache_key}_metadata.json")
    
    def _load_from_disk(self, cache_key: str) -> Optional[nx.MultiDiGraph]:
        """Load graph from disk cache."""
        file_path = self._get_file_path(cache_key)
        
        if not os.path.exists(file_path):
            return None
        
        try:
            import osmnx as ox
            return ox.load_graphml(file_path)
        except Exception as e:
            print(f"Error loading cached graph: {e}")
            return None
    
    def _save_to_disk(
        self,
        cache_key: str,
        graph: nx.MultiDiGraph,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Save graph to disk cache."""
        file_path = self._get_file_path(cache_key)
        
        try:
            import osmnx as ox
            ox.save_graphml(graph, file_path)
            
            # Save metadata
            if metadata:
                metadata_path = self._get_metadata_path(cache_key)
                metadata['cached_at'] = datetime.utcnow().isoformat() + 'Z'
                with open(metadata_path, 'w') as f:
                    json.dump(metadata, f, indent=2)
        except Exception as e:
            print(f"Error saving graph to cache: {e}")
