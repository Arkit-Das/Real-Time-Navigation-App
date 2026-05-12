"""
Penalty Model Module

Defines penalty functions for route computation.
"""

from typing import Dict, Tuple, Optional, List
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class PenaltyType(Enum):
    """Types of routing penalties."""
    
    TRAFFIC = "traffic"
    ROAD_TYPE = "road_type"
    TOLL = "toll"
    TURN = "turn"
    ELEVATION = "elevation"
    TIME_OF_DAY = "time_of_day"
    WEATHER = "weather"
    INCIDENT = "incident"
    USER_PREFERENCE = "user_preference"


@dataclass
class PenaltyConfig:
    """Configuration for a penalty type."""
    
    penalty_type: PenaltyType
    weight: float = 1.0
    enabled: bool = True
    min_value: float = 0.1
    max_value: float = 10.0


@dataclass
class TrafficPenalty:
    """Traffic-based penalty data."""
    
    edge: Tuple[int, int]
    congestion_level: float  # 0-1 scale
    speed_ratio: float       # actual/max speed
    timestamp: datetime
    source: str = "live"


@dataclass
class EdgePenalty:
    """Combined penalty for an edge."""
    
    multiplier: float
    components: Dict[PenaltyType, float] = field(default_factory=dict)


class PenaltyModel:
    """
    Model for computing route penalties.
    
    Penalties affect edge weights to influence route selection.
    Higher penalties make edges less attractive for routing.
    """
    
    def __init__(self):
        """Initialize penalty model with default configuration."""
        self.configs: Dict[PenaltyType, PenaltyConfig] = {
            PenaltyType.TRAFFIC: PenaltyConfig(
                PenaltyType.TRAFFIC, weight=2.0
            ),
            PenaltyType.ROAD_TYPE: PenaltyConfig(
                PenaltyType.ROAD_TYPE, weight=1.0
            ),
            PenaltyType.TOLL: PenaltyConfig(
                PenaltyType.TOLL, weight=1.5
            ),
            PenaltyType.TURN: PenaltyConfig(
                PenaltyType.TURN, weight=0.2
            ),
            PenaltyType.ELEVATION: PenaltyConfig(
                PenaltyType.ELEVATION, weight=0.5
            ),
            PenaltyType.TIME_OF_DAY: PenaltyConfig(
                PenaltyType.TIME_OF_DAY, weight=1.0
            ),
            PenaltyType.WEATHER: PenaltyConfig(
                PenaltyType.WEATHER, weight=1.0
            ),
            PenaltyType.INCIDENT: PenaltyConfig(
                PenaltyType.INCIDENT, weight=5.0
            ),
            PenaltyType.USER_PREFERENCE: PenaltyConfig(
                PenaltyType.USER_PREFERENCE, weight=1.0
            ),
        }
        
        # Cached traffic data
        self._traffic_cache: Dict[Tuple[int, int], TrafficPenalty] = {}
        
        # Road type preferences
        self.road_type_penalties = {
            'motorway': 0.8,
            'trunk': 0.9,
            'primary': 1.0,
            'secondary': 1.1,
            'tertiary': 1.2,
            'residential': 1.3,
            'service': 1.5,
            'unclassified': 1.4,
        }

        # Temporal penalty profiles used by the fluid routing benchmark and runtime.
        self._temporal_profiles = {
            'morning_peak': {
                'motorway': 1.20,
                'trunk': 1.30,
                'primary': 2.40,
                'secondary': 1.90,
                'tertiary': 1.40,
                'residential': 1.10,
                'service': 1.18,
                'unclassified': 1.20,
            },
            'evening_peak': {
                'motorway': 1.25,
                'trunk': 1.35,
                'primary': 2.50,
                'secondary': 1.95,
                'tertiary': 1.45,
                'residential': 1.12,
                'service': 1.20,
                'unclassified': 1.22,
            },
            'off_peak': {
                'motorway': 1.00,
                'trunk': 1.00,
                'primary': 1.00,
                'secondary': 1.00,
                'tertiary': 1.00,
                'residential': 1.00,
                'service': 1.00,
                'unclassified': 1.00,
            },
        }
    
    def compute_edge_penalty(
        self,
        edge: Tuple[int, int],
        edge_data: Dict,
        **context,
    ) -> EdgePenalty:
        """
        Compute total penalty for an edge.
        
        Args:
            edge: Edge tuple (u, v)
            edge_data: Edge attributes from graph
            **context: Additional context (time_of_day, weather, etc.)
        
        Returns:
            EdgePenalty with multiplier and component breakdown
        """
        components: Dict[PenaltyType, float] = {}
        total_multiplier = 1.0
        
        # Traffic penalty
        if self.configs[PenaltyType.TRAFFIC].enabled:
            traffic_mult = self._compute_traffic_penalty(edge)
            if traffic_mult != 1.0:
                components[PenaltyType.TRAFFIC] = traffic_mult
                total_multiplier *= traffic_mult
        
        # Road type penalty
        if self.configs[PenaltyType.ROAD_TYPE].enabled:
            road_mult = self._compute_road_type_penalty(edge_data)
            if road_mult != 1.0:
                components[PenaltyType.ROAD_TYPE] = road_mult
                total_multiplier *= road_mult
        
        # Toll penalty
        if self.configs[PenaltyType.TOLL].enabled:
            toll_mult = self._compute_toll_penalty(edge_data)
            if toll_mult != 1.0:
                components[PenaltyType.TOLL] = toll_mult
                total_multiplier *= toll_mult
        
        # Time of day penalty
        if self.configs[PenaltyType.TIME_OF_DAY].enabled:
            time_of_day = context.get('time_of_day')
            if time_of_day is None:
                time_of_day = 0
            time_mult = self._compute_time_penalty(edge_data, time_of_day)
            if time_mult != 1.0:
                components[PenaltyType.TIME_OF_DAY] = time_mult
                total_multiplier *= time_mult
        
        # Incident penalty
        if self.configs[PenaltyType.INCIDENT].enabled:
            incident_mult = self._compute_incident_penalty(
                edge,
                context.get('incidents', []),
            )
            if incident_mult != 1.0:
                components[PenaltyType.INCIDENT] = incident_mult
                total_multiplier *= incident_mult
        
        # Clamp total multiplier
        min_val = min(cfg.min_value for cfg in self.configs.values())
        max_val = max(cfg.max_value for cfg in self.configs.values())
        total_multiplier = max(min_val, min(max_val, total_multiplier))
        
        return EdgePenalty(
            multiplier=total_multiplier,
            components=components,
        )
    
    def update_traffic(
        self,
        traffic_data: List[TrafficPenalty],
    ) -> None:
        """
        Update traffic penalty cache.
        
        Args:
            traffic_data: List of traffic penalty updates
        """
        for data in traffic_data:
            self._traffic_cache[data.edge] = data
    
    def clear_traffic_cache(self) -> None:
        """Clear all cached traffic data."""
        self._traffic_cache.clear()

    def temporal_penalty_factor(
        self,
        edge_data: Dict,
        hour: Optional[int] = None,
        traffic_calibration: float = 1.0,
    ) -> float:
        """
        Compute time-aware penalty factor for an edge.

        This is the core temporal penalty function:
            T_fluid = T_base * P_t
        where P_t changes by road type and hour of day.
        """
        active_hour = int(hour) % 24 if hour is not None else 0
        road_type = edge_data.get('highway', 'unclassified')

        if isinstance(road_type, list):
            road_type = road_type[0] if road_type else 'unclassified'

        if 7 <= active_hour <= 10:
            profile = self._temporal_profiles['morning_peak']
        elif 17 <= active_hour <= 20:
            profile = self._temporal_profiles['evening_peak']
        else:
            profile = self._temporal_profiles['off_peak']

        road_penalty = float(profile.get(road_type, profile['unclassified']))

        calibration = 0.5 + (0.5 * max(0.5, min(3.0, traffic_calibration)))
        road_penalty = road_penalty * calibration

        condition = self._compute_condition_factor(edge_data)
        road_penalty = road_penalty * condition

        # Light topology-aware adjustments to discourage unstable transitions.
        if edge_data.get('bridge') in {'yes', True}:
            road_penalty *= 1.05
        if edge_data.get('junction') == 'roundabout':
            road_penalty *= 1.08

        return max(0.60, min(5.0, road_penalty))

    def _compute_condition_factor(self, edge_data: Dict) -> float:
        surface_map = {
            'asphalt': 1.0,
            'concrete': 1.05,
            'paved': 1.05,
            'unpaved': 1.4,
            'gravel': 1.35,
            'dirt': 1.7,
            'mud': 2.0,
            'compacted': 1.2,
            'fine_gravel': 1.25,
        }
        smoothness_map = {
            'excellent': 0.95,
            'good': 1.0,
            'intermediate': 1.1,
            'bad': 1.25,
            'very_bad': 1.5,
            'horrible': 1.8,
        }
        surface = edge_data.get('surface', None)
        smoothness = edge_data.get('smoothness', None)

        # Default 1.1 instead of 1.0 because Indian roads frequently have
        # undocumented surface issues not captured in OSM tags.
        # Change to 1.0 for better-mapped regions.
        factor = surface_map.get(surface, 1.1)
        factor *= smoothness_map.get(smoothness, 1.0)

        lanes = edge_data.get('lanes', 1)
        try:
            lanes = int(lanes) if not isinstance(lanes, list) else int(lanes[0])
        except (ValueError, TypeError):
            lanes = 1
        road_type = edge_data.get('highway', '')
        if lanes >= 3 and road_type in ('primary', 'trunk', 'motorway'):
            factor *= 0.9

        return round(max(0.8, min(2.5, factor)), 3)

    def estimate_travel_time_seconds(
        self,
        edge_data: Dict,
        hour: Optional[int] = None,
        traffic_calibration: float = 1.0,
        default_speed_kmh: float = 40.0,
    ) -> float:
        """Estimate edge travel time after applying temporal penalties."""
        distance_m = float(edge_data.get('length', 100.0))
        speed_kmh = self._parse_speed_kmh(
            edge_data.get('maxspeed'),
            default_kmh=default_speed_kmh,
        )
        speed_mps = max(speed_kmh * 1000 / 3600, 0.1)
        base_time_s = distance_m / speed_mps
        return base_time_s * self.temporal_penalty_factor(
            edge_data,
            hour=hour,
            traffic_calibration=traffic_calibration,
        )
    
    def set_penalty_weight(
        self,
        penalty_type: PenaltyType,
        weight: float,
    ) -> None:
        """
        Set weight for a penalty type.
        
        Args:
            penalty_type: Type of penalty
            weight: New weight value
        """
        if penalty_type in self.configs:
            self.configs[penalty_type].weight = weight
    
    def enable_penalty(
        self,
        penalty_type: PenaltyType,
        enabled: bool = True,
    ) -> None:
        """
        Enable or disable a penalty type.
        
        Args:
            penalty_type: Type of penalty
            enabled: Whether to enable
        """
        if penalty_type in self.configs:
            self.configs[penalty_type].enabled = enabled
    
    def _compute_traffic_penalty(
        self,
        edge: Tuple[int, int],
    ) -> float:
        """Compute traffic-based penalty."""
        if edge not in self._traffic_cache:
            return 1.0
        
        traffic = self._traffic_cache[edge]
        config = self.configs[PenaltyType.TRAFFIC]
        
        # Congestion increases penalty
        # speed_ratio decreases penalty (faster = better)
        congestion_factor = 1 + (traffic.congestion_level * config.weight)
        speed_factor = 2 - traffic.speed_ratio  # Inverse relationship
        
        return congestion_factor * speed_factor
    
    def _compute_road_type_penalty(
        self,
        edge_data: Dict,
    ) -> float:
        """Compute road type penalty."""
        highway = edge_data.get('highway', 'unclassified')
        
        # Handle list values
        if isinstance(highway, list):
            highway = highway[0] if highway else 'unclassified'
        
        base_penalty = self.road_type_penalties.get(highway, 1.3)
        config = self.configs[PenaltyType.ROAD_TYPE]
        
        # Adjust by weight
        return 1 + (base_penalty - 1) * config.weight
    
    def _compute_toll_penalty(
        self,
        edge_data: Dict,
    ) -> float:
        """Compute toll road penalty."""
        is_toll = edge_data.get('toll', False)
        
        if not is_toll:
            return 1.0
        
        return self.configs[PenaltyType.TOLL].weight
    
    def _compute_time_penalty(
        self,
        edge_data: Dict,
        hour: int,
    ) -> float:
        """Compute time-of-day penalty (rush hour, etc.)."""
        # Rush hour penalties
        is_rush_hour = (7 <= hour <= 9) or (17 <= hour <= 19)
        
        if not is_rush_hour:
            return 1.0
        
        # Higher capacity roads less affected
        highway = edge_data.get('highway', 'residential')
        if highway in ['motorway', 'trunk', 'primary']:
            return 1.2
        
        return 1.5 * self.configs[PenaltyType.TIME_OF_DAY].weight
    
    def _compute_incident_penalty(
        self,
        edge: Tuple[int, int],
        incidents: List[Dict],
    ) -> float:
        """Compute penalty for active incidents."""
        for incident in incidents:
            if incident.get('edge') == edge:
                severity = incident.get('severity', 1.0)
                config = self.configs[PenaltyType.INCIDENT]
                return 1 + (severity * config.weight)
        
        return 1.0

    def _parse_speed_kmh(
        self,
        raw_speed,
        default_kmh: float,
    ) -> float:
        """Parse OSM maxspeed values to numeric km/h."""
        if isinstance(raw_speed, (int, float)):
            return max(float(raw_speed), 1.0)

        if isinstance(raw_speed, list) and raw_speed:
            return self._parse_speed_kmh(raw_speed[0], default_kmh)

        if isinstance(raw_speed, str):
            lowered = raw_speed.lower().strip()
            token = lowered.split()[0]
            try:
                value = float(token)
                if 'mph' in lowered:
                    value *= 1.60934
                return max(value, 1.0)
            except ValueError:
                return max(default_kmh, 1.0)

        return max(default_kmh, 1.0)
