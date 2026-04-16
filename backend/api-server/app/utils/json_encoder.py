"""
JSON Encoder Utility

Custom JSON encoders for handling special types.
"""

import json
from datetime import datetime, date
from decimal import Decimal
from typing import Any


class CustomJSONEncoder(json.JSONEncoder):
    """
    Custom JSON encoder that handles additional Python types.
    
    Supports:
    - datetime/date objects
    - Decimal numbers
    - Sets (converted to lists)
    - Objects with to_dict() method
    """
    
    def default(self, obj: Any) -> Any:
        """
        Serialize objects to JSON-compatible types.
        
        Args:
            obj: Object to serialize
        
        Returns:
            JSON-compatible representation
        """
        # Handle datetime
        if isinstance(obj, datetime):
            return obj.isoformat() + 'Z'
        
        # Handle date
        if isinstance(obj, date):
            return obj.isoformat()
        
        # Handle Decimal
        if isinstance(obj, Decimal):
            return float(obj)
        
        # Handle sets
        if isinstance(obj, set):
            return list(obj)
        
        # Handle objects with to_dict method
        if hasattr(obj, 'to_dict'):
            return obj.to_dict()
        
        # Handle objects with __dict__
        if hasattr(obj, '__dict__'):
            return obj.__dict__
        
        return super().default(obj)


def jsonify_response(data: Any) -> str:
    """
    Serialize data to JSON string using custom encoder.
    
    Args:
        data: Data to serialize
    
    Returns:
        JSON string
    """
    return json.dumps(data, cls=CustomJSONEncoder)


def safe_json_loads(data: str) -> Any:
    """
    Safely parse JSON string.
    
    Args:
        data: JSON string to parse
    
    Returns:
        Parsed data or None if parsing fails
    """
    try:
        return json.loads(data)
    except (json.JSONDecodeError, TypeError):
        return None
