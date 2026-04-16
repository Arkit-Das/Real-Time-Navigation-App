"""
Tool Router Module

Routes AI decisions to appropriate tools and services.
"""

from typing import Dict, Any, Optional, Callable, List
from dataclasses import dataclass
from enum import Enum


class ToolType(Enum):
    """Types of available tools."""
    
    GEOCODE = "geocode"
    REVERSE_GEOCODE = "reverse_geocode"
    SEARCH_PLACES = "search_places"
    COMPUTE_ROUTE = "compute_route"
    CHECK_TRAFFIC = "check_traffic"
    GET_WEATHER = "get_weather"
    SEARCH_POI = "search_poi"


@dataclass
class ToolDefinition:
    """Definition of a tool for the AI agent."""
    
    name: str
    tool_type: ToolType
    description: str
    parameters: Dict[str, Any]
    required_params: List[str]
    handler: Optional[Callable] = None


@dataclass
class ToolCall:
    """A tool invocation request."""
    
    tool_type: ToolType
    parameters: Dict[str, Any]


@dataclass
class ToolResult:
    """Result of a tool invocation."""
    
    success: bool
    data: Any
    error: Optional[str] = None


class ToolRouter:
    """
    Routes AI decisions to appropriate tools.
    
    Acts as a bridge between the AI agent's decisions
    and the actual service implementations.
    """
    
    def __init__(self):
        """Initialize the tool router."""
        self.tools: Dict[ToolType, ToolDefinition] = {}
        self._register_default_tools()
    
    def register_tool(
        self,
        tool_def: ToolDefinition,
    ) -> None:
        """
        Register a tool with the router.
        
        Args:
            tool_def: Tool definition
        """
        self.tools[tool_def.tool_type] = tool_def
    
    def get_tool_definitions(self) -> List[Dict[str, Any]]:
        """
        Get tool definitions for the AI model.
        
        Returns:
            List of tool definitions in AI-friendly format
        """
        definitions = []
        
        for tool in self.tools.values():
            definitions.append({
                'name': tool.name,
                'type': tool.tool_type.value,
                'description': tool.description,
                'parameters': tool.parameters,
                'required': tool.required_params,
            })
        
        return definitions
    
    def route(self, tool_call: ToolCall) -> ToolResult:
        """
        Route a tool call to its handler.
        
        Args:
            tool_call: Tool invocation request
        
        Returns:
            Result of the tool execution
        """
        if tool_call.tool_type not in self.tools:
            return ToolResult(
                success=False,
                data=None,
                error=f"Unknown tool: {tool_call.tool_type}",
            )
        
        tool = self.tools[tool_call.tool_type]
        
        # Validate required parameters
        for param in tool.required_params:
            if param not in tool_call.parameters:
                return ToolResult(
                    success=False,
                    data=None,
                    error=f"Missing required parameter: {param}",
                )
        
        # Execute handler if available
        if tool.handler:
            try:
                result = tool.handler(**tool_call.parameters)
                return ToolResult(success=True, data=result)
            except Exception as e:
                return ToolResult(
                    success=False,
                    data=None,
                    error=str(e),
                )
        
        # Return mock result if no handler
        return self._mock_tool_result(tool_call)
    
    def route_multiple(
        self,
        tool_calls: List[ToolCall],
    ) -> List[ToolResult]:
        """
        Route multiple tool calls.
        
        Args:
            tool_calls: List of tool invocation requests
        
        Returns:
            List of tool results
        """
        return [self.route(call) for call in tool_calls]
    
    def _register_default_tools(self):
        """Register default tool definitions."""
        
        # Geocode tool
        self.register_tool(ToolDefinition(
            name="geocode",
            tool_type=ToolType.GEOCODE,
            description="Convert a place name or address to coordinates",
            parameters={
                "address": {
                    "type": "string",
                    "description": "Address or place name to geocode"
                },
                "region": {
                    "type": "string",
                    "description": "Region hint (e.g., 'IN' for India)"
                }
            },
            required_params=["address"],
        ))
        
        # Reverse geocode tool
        self.register_tool(ToolDefinition(
            name="reverse_geocode",
            tool_type=ToolType.REVERSE_GEOCODE,
            description="Convert coordinates to an address",
            parameters={
                "lat": {
                    "type": "number",
                    "description": "Latitude"
                },
                "lon": {
                    "type": "number",
                    "description": "Longitude"
                }
            },
            required_params=["lat", "lon"],
        ))
        
        # Search places tool
        self.register_tool(ToolDefinition(
            name="search_places",
            tool_type=ToolType.SEARCH_PLACES,
            description="Search for places by name or type",
            parameters={
                "query": {
                    "type": "string",
                    "description": "Search query"
                },
                "near": {
                    "type": "object",
                    "description": "Location to search near (lat, lon)"
                },
                "radius_m": {
                    "type": "integer",
                    "description": "Search radius in meters"
                }
            },
            required_params=["query"],
        ))
        
        # Compute route tool
        self.register_tool(ToolDefinition(
            name="compute_route",
            tool_type=ToolType.COMPUTE_ROUTE,
            description="Compute a route between locations",
            parameters={
                "origin": {
                    "type": "object",
                    "description": "Origin location (lat, lon)"
                },
                "destination": {
                    "type": "object",
                    "description": "Destination location (lat, lon)"
                },
                "waypoints": {
                    "type": "array",
                    "description": "Optional waypoints"
                },
                "route_type": {
                    "type": "string",
                    "description": "Route type (fastest, shortest, balanced)"
                }
            },
            required_params=["origin", "destination"],
        ))
        
        # Check traffic tool
        self.register_tool(ToolDefinition(
            name="check_traffic",
            tool_type=ToolType.CHECK_TRAFFIC,
            description="Check traffic conditions along a route or area",
            parameters={
                "path": {
                    "type": "array",
                    "description": "Route path as coordinate array"
                },
                "bounds": {
                    "type": "object",
                    "description": "Bounding box (north, south, east, west)"
                }
            },
            required_params=[],
        ))
        
        # Search POI tool
        self.register_tool(ToolDefinition(
            name="search_poi",
            tool_type=ToolType.SEARCH_POI,
            description="Search for points of interest by category",
            parameters={
                "category": {
                    "type": "string",
                    "description": "POI category (restaurant, gas_station, hospital, etc.)"
                },
                "location": {
                    "type": "object",
                    "description": "Search center (lat, lon)"
                },
                "radius_m": {
                    "type": "integer",
                    "description": "Search radius in meters"
                }
            },
            required_params=["category", "location"],
        ))
    
    def _mock_tool_result(self, tool_call: ToolCall) -> ToolResult:
        """
        Generate mock result for testing.
        
        Args:
            tool_call: Tool call to mock
        
        Returns:
            Mock tool result
        """
        tool_type = tool_call.tool_type
        params = tool_call.parameters
        
        if tool_type == ToolType.GEOCODE:
            return ToolResult(
                success=True,
                data={
                    'lat': 21.0077,
                    'lon': 75.5626,
                    'formatted_address': params.get('address', 'Unknown'),
                    'confidence': 0.9,
                }
            )
        
        elif tool_type == ToolType.REVERSE_GEOCODE:
            return ToolResult(
                success=True,
                data={
                    'address': 'Mock Address',
                    'city': 'Jalgaon',
                    'state': 'Maharashtra',
                    'country': 'India',
                }
            )
        
        elif tool_type == ToolType.SEARCH_PLACES:
            return ToolResult(
                success=True,
                data={
                    'results': [
                        {
                            'name': f"Result for '{params.get('query')}'",
                            'lat': 21.0077,
                            'lon': 75.5626,
                            'type': 'place',
                        }
                    ]
                }
            )
        
        elif tool_type == ToolType.COMPUTE_ROUTE:
            return ToolResult(
                success=True,
                data={
                    'distance_m': 5000,
                    'duration_s': 600,
                    'path': [[21.0077, 75.5626], [21.0100, 75.5700]],
                    'polyline': 'mock_polyline',
                }
            )
        
        elif tool_type == ToolType.CHECK_TRAFFIC:
            return ToolResult(
                success=True,
                data={
                    'traffic_level': 'moderate',
                    'delay_minutes': 5,
                    'incidents': [],
                }
            )
        
        elif tool_type == ToolType.SEARCH_POI:
            return ToolResult(
                success=True,
                data={
                    'results': [
                        {
                            'name': f"Mock {params.get('category')}",
                            'lat': params.get('location', {}).get('lat', 21.0077),
                            'lon': params.get('location', {}).get('lon', 75.5626),
                            'category': params.get('category'),
                        }
                    ]
                }
            )
        
        return ToolResult(
            success=False,
            data=None,
            error="No mock available for this tool",
        )
