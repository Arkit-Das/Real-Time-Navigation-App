"""
Coordinate Utilities Module

Common coordinate transformation and calculation utilities.
"""

import math
from typing import Tuple, List, Optional


# Earth's radius in meters
EARTH_RADIUS_M = 6371000


def haversine_distance(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
) -> float:
    """
    Calculate the great-circle distance between two points.
    
    Uses the Haversine formula for accurate distance on Earth's surface.
    
    Args:
        lat1: Latitude of first point in degrees
        lon1: Longitude of first point in degrees
        lat2: Latitude of second point in degrees
        lon2: Longitude of second point in degrees
    
    Returns:
        Distance in meters
    """
    lat1_rad = math.radians(lat1)
    lon1_rad = math.radians(lon1)
    lat2_rad = math.radians(lat2)
    lon2_rad = math.radians(lon2)
    
    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad
    
    a = math.sin(dlat / 2) ** 2 + \
        math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2) ** 2
    c = 2 * math.asin(math.sqrt(a))
    
    return EARTH_RADIUS_M * c


def bearing(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
) -> float:
    """
    Calculate the initial bearing from point 1 to point 2.
    
    Args:
        lat1: Latitude of starting point in degrees
        lon1: Longitude of starting point in degrees
        lat2: Latitude of ending point in degrees
        lon2: Longitude of ending point in degrees
    
    Returns:
        Bearing in degrees (0-360, where 0 is north)
    """
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    dlon = math.radians(lon2 - lon1)
    
    x = math.sin(dlon) * math.cos(lat2_rad)
    y = math.cos(lat1_rad) * math.sin(lat2_rad) - \
        math.sin(lat1_rad) * math.cos(lat2_rad) * math.cos(dlon)
    
    bearing_rad = math.atan2(x, y)
    bearing_deg = math.degrees(bearing_rad)
    
    # Normalize to 0-360
    return (bearing_deg + 360) % 360


def destination_point(
    lat: float,
    lon: float,
    bearing_deg: float,
    distance_m: float,
) -> Tuple[float, float]:
    """
    Calculate destination point given start, bearing, and distance.
    
    Args:
        lat: Starting latitude in degrees
        lon: Starting longitude in degrees
        bearing_deg: Bearing in degrees
        distance_m: Distance in meters
    
    Returns:
        Tuple of (latitude, longitude) of destination
    """
    lat_rad = math.radians(lat)
    lon_rad = math.radians(lon)
    bearing_rad = math.radians(bearing_deg)
    
    angular_distance = distance_m / EARTH_RADIUS_M
    
    lat2_rad = math.asin(
        math.sin(lat_rad) * math.cos(angular_distance) +
        math.cos(lat_rad) * math.sin(angular_distance) * math.cos(bearing_rad)
    )
    
    lon2_rad = lon_rad + math.atan2(
        math.sin(bearing_rad) * math.sin(angular_distance) * math.cos(lat_rad),
        math.cos(angular_distance) - math.sin(lat_rad) * math.sin(lat2_rad)
    )
    
    return math.degrees(lat2_rad), math.degrees(lon2_rad)


def polyline_length(
    coordinates: List[List[float]],
) -> float:
    """
    Calculate total length of a polyline.
    
    Args:
        coordinates: List of [lat, lon] pairs
    
    Returns:
        Total length in meters
    """
    total = 0.0
    
    for i in range(len(coordinates) - 1):
        lat1, lon1 = coordinates[i]
        lat2, lon2 = coordinates[i + 1]
        total += haversine_distance(lat1, lon1, lat2, lon2)
    
    return total


def simplify_polyline(
    coordinates: List[List[float]],
    tolerance_m: float = 10.0,
) -> List[List[float]]:
    """
    Simplify a polyline using the Ramer-Douglas-Peucker algorithm.
    
    Args:
        coordinates: List of [lat, lon] pairs
        tolerance_m: Maximum deviation tolerance in meters
    
    Returns:
        Simplified coordinate list
    """
    if len(coordinates) <= 2:
        return coordinates
    
    # Find the point with maximum distance from the line
    max_dist = 0
    max_idx = 0
    
    start = coordinates[0]
    end = coordinates[-1]
    
    for i in range(1, len(coordinates) - 1):
        dist = _perpendicular_distance(coordinates[i], start, end)
        if dist > max_dist:
            max_dist = dist
            max_idx = i
    
    # If max distance exceeds tolerance, recursively simplify
    if max_dist > tolerance_m:
        left = simplify_polyline(coordinates[:max_idx + 1], tolerance_m)
        right = simplify_polyline(coordinates[max_idx:], tolerance_m)
        return left[:-1] + right
    else:
        return [start, end]


def _perpendicular_distance(
    point: List[float],
    line_start: List[float],
    line_end: List[float],
) -> float:
    """Calculate perpendicular distance from point to line."""
    # Approximate using planar geometry for small distances
    lat_p, lon_p = point
    lat_s, lon_s = line_start
    lat_e, lon_e = line_end
    
    # Convert to approximate meters
    lat_scale = 111320  # meters per degree latitude
    lon_scale = 111320 * math.cos(math.radians(lat_p))
    
    x_p = (lon_p - lon_s) * lon_scale
    y_p = (lat_p - lat_s) * lat_scale
    x_e = (lon_e - lon_s) * lon_scale
    y_e = (lat_e - lat_s) * lat_scale
    
    # Line length squared
    line_len_sq = x_e * x_e + y_e * y_e
    
    if line_len_sq == 0:
        return math.sqrt(x_p * x_p + y_p * y_p)
    
    # Projection of point onto line
    t = max(0, min(1, (x_p * x_e + y_p * y_e) / line_len_sq))
    
    proj_x = t * x_e
    proj_y = t * y_e
    
    return math.sqrt((x_p - proj_x) ** 2 + (y_p - proj_y) ** 2)


def bounding_box(
    coordinates: List[List[float]],
    padding_m: float = 0,
) -> Tuple[float, float, float, float]:
    """
    Calculate bounding box for a set of coordinates.
    
    Args:
        coordinates: List of [lat, lon] pairs
        padding_m: Optional padding in meters
    
    Returns:
        Tuple of (min_lat, min_lon, max_lat, max_lon)
    """
    if not coordinates:
        return (0, 0, 0, 0)
    
    lats = [c[0] for c in coordinates]
    lons = [c[1] for c in coordinates]
    
    min_lat = min(lats)
    max_lat = max(lats)
    min_lon = min(lons)
    max_lon = max(lons)
    
    # Add padding
    if padding_m > 0:
        # Approximate degrees per meter
        lat_deg_per_m = 1 / 111320
        lon_deg_per_m = 1 / (111320 * math.cos(math.radians((min_lat + max_lat) / 2)))
        
        lat_padding = padding_m * lat_deg_per_m
        lon_padding = padding_m * lon_deg_per_m
        
        min_lat -= lat_padding
        max_lat += lat_padding
        min_lon -= lon_padding
        max_lon += lon_padding
    
    return (min_lat, min_lon, max_lat, max_lon)


def interpolate_along_path(
    coordinates: List[List[float]],
    distance_m: float,
) -> Optional[Tuple[float, float]]:
    """
    Find a point at a given distance along a path.
    
    Args:
        coordinates: List of [lat, lon] pairs
        distance_m: Distance from start in meters
    
    Returns:
        (lat, lon) of interpolated point, or None if distance exceeds path length
    """
    if not coordinates or distance_m < 0:
        return None
    
    remaining = distance_m
    
    for i in range(len(coordinates) - 1):
        lat1, lon1 = coordinates[i]
        lat2, lon2 = coordinates[i + 1]
        
        segment_length = haversine_distance(lat1, lon1, lat2, lon2)
        
        if remaining <= segment_length:
            # Point is within this segment
            fraction = remaining / segment_length if segment_length > 0 else 0
            lat = lat1 + (lat2 - lat1) * fraction
            lon = lon1 + (lon2 - lon1) * fraction
            return (lat, lon)
        
        remaining -= segment_length
    
    # Distance exceeds path length
    return None


def nearest_point_on_segment(
    point: Tuple[float, float],
    segment_start: Tuple[float, float],
    segment_end: Tuple[float, float],
) -> Tuple[float, float, float]:
    """
    Find the nearest point on a line segment to a given point.
    
    Args:
        point: (lat, lon) of the point
        segment_start: (lat, lon) of segment start
        segment_end: (lat, lon) of segment end
    
    Returns:
        (lat, lon, distance_m) of nearest point and distance
    """
    lat_p, lon_p = point
    lat_s, lon_s = segment_start
    lat_e, lon_e = segment_end
    
    # Use approximate planar geometry
    lat_scale = 111320
    lon_scale = 111320 * math.cos(math.radians(lat_p))
    
    x_p = (lon_p - lon_s) * lon_scale
    y_p = (lat_p - lat_s) * lat_scale
    x_e = (lon_e - lon_s) * lon_scale
    y_e = (lat_e - lat_s) * lat_scale
    
    line_len_sq = x_e * x_e + y_e * y_e
    
    if line_len_sq == 0:
        return (lat_s, lon_s, haversine_distance(lat_p, lon_p, lat_s, lon_s))
    
    # Clamp t to [0, 1] to stay on segment
    t = max(0, min(1, (x_p * x_e + y_p * y_e) / line_len_sq))
    
    # Calculate nearest point
    nearest_lat = lat_s + t * (lat_e - lat_s)
    nearest_lon = lon_s + t * (lon_e - lon_s)
    
    distance = haversine_distance(lat_p, lon_p, nearest_lat, nearest_lon)
    
    return (nearest_lat, nearest_lon, distance)


def encode_polyline(
    coordinates: List[List[float]],
    precision: int = 5,
) -> str:
    """
    Encode a polyline using Google's Polyline Algorithm.
    
    Args:
        coordinates: List of [lat, lon] pairs
        precision: Decimal precision (default 5 for Google, 6 for OSRM)
    
    Returns:
        Encoded polyline string
    """
    result = []
    prev_lat = 0
    prev_lon = 0
    factor = 10 ** precision
    
    for lat, lon in coordinates:
        lat_int = round(lat * factor)
        lon_int = round(lon * factor)
        
        result.append(_encode_signed_number(lat_int - prev_lat))
        result.append(_encode_signed_number(lon_int - prev_lon))
        
        prev_lat = lat_int
        prev_lon = lon_int
    
    return ''.join(result)


def decode_polyline(
    encoded: str,
    precision: int = 5,
) -> List[List[float]]:
    """
    Decode a polyline string to coordinates.
    
    Args:
        encoded: Encoded polyline string
        precision: Decimal precision
    
    Returns:
        List of [lat, lon] pairs
    """
    coordinates = []
    index = 0
    lat = 0
    lon = 0
    factor = 10 ** precision
    
    while index < len(encoded):
        lat_change, index = _decode_unsigned_number(encoded, index)
        lon_change, index = _decode_unsigned_number(encoded, index)
        
        lat += _decode_signed(lat_change)
        lon += _decode_signed(lon_change)
        
        coordinates.append([lat / factor, lon / factor])
    
    return coordinates


def _encode_signed_number(num: int) -> str:
    """Encode a signed number for polyline."""
    sgn_num = ~(num << 1) if num < 0 else (num << 1)
    return _encode_number(sgn_num)


def _encode_number(num: int) -> str:
    """Encode an unsigned number for polyline."""
    result = []
    while num >= 0x20:
        result.append(chr((0x20 | (num & 0x1f)) + 63))
        num >>= 5
    result.append(chr(num + 63))
    return ''.join(result)


def _decode_unsigned_number(
    encoded: str,
    index: int,
) -> Tuple[int, int]:
    """Decode an unsigned number from polyline."""
    result = 0
    shift = 0
    
    while True:
        b = ord(encoded[index]) - 63
        index += 1
        result |= (b & 0x1f) << shift
        shift += 5
        if b < 0x20:
            break
    
    return result, index


def _decode_signed(num: int) -> int:
    """Decode a signed number from unsigned representation."""
    return ~(num >> 1) if num & 1 else (num >> 1)
