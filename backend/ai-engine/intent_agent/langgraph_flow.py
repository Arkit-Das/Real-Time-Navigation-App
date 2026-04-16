"""
LangGraph Flow Module

Defines the LangGraph workflow for intent processing.
"""

from typing import Dict, Any, List, Optional, TypedDict
from enum import Enum

# Note: In production, uncomment these imports
# from langgraph.graph import StateGraph, END
# from langgraph.prebuilt import ToolExecutor


class FlowState(TypedDict):
    """State for the intent processing flow."""
    
    input_text: str
    context: Dict[str, Any]
    intent_type: Optional[str]
    confidence: float
    locations: List[Dict[str, Any]]
    resolved_locations: List[Dict[str, Any]]
    preferences: Dict[str, Any]
    route_request: Optional[Dict[str, Any]]
    error: Optional[str]
    is_complete: bool


class FlowNode(Enum):
    """Nodes in the intent processing flow."""
    
    PARSE_INTENT = "parse_intent"
    EXTRACT_LOCATIONS = "extract_locations"
    RESOLVE_LOCATIONS = "resolve_locations"
    BUILD_ROUTE_REQUEST = "build_route_request"
    HANDLE_ERROR = "handle_error"


def create_initial_state(
    input_text: str,
    context: Optional[Dict[str, Any]] = None,
) -> FlowState:
    """
    Create initial state for the flow.
    
    Args:
        input_text: User's input text
        context: Optional context dict
    
    Returns:
        Initial FlowState
    """
    return FlowState(
        input_text=input_text,
        context=context or {},
        intent_type=None,
        confidence=0.0,
        locations=[],
        resolved_locations=[],
        preferences={},
        route_request=None,
        error=None,
        is_complete=False,
    )


def parse_intent_node(state: FlowState) -> FlowState:
    """
    Parse the user's intent from input text.
    
    Args:
        state: Current flow state
    
    Returns:
        Updated state with intent parsed
    """
    from .agent import NavigationIntentAgent
    
    agent = NavigationIntentAgent(use_llm=False)
    result = agent.parse(state["input_text"], state["context"])
    
    state["intent_type"] = result.intent_type.value
    state["confidence"] = result.confidence
    state["preferences"] = result.preferences
    
    return state


def extract_locations_node(state: FlowState) -> FlowState:
    """
    Extract location mentions from text.
    
    Args:
        state: Current flow state
    
    Returns:
        Updated state with locations extracted
    """
    from .agent import NavigationIntentAgent
    
    agent = NavigationIntentAgent(use_llm=False)
    locations = agent.extract_locations(state["input_text"])
    
    state["locations"] = locations
    
    return state


def resolve_locations_node(state: FlowState) -> FlowState:
    """
    Resolve location text to coordinates.
    
    Args:
        state: Current flow state
    
    Returns:
        Updated state with locations resolved
    """
    # In production, this would use a geocoding service
    resolved = []
    
    for loc in state["locations"]:
        resolved_loc = {
            **loc,
            'resolved': True,
            'lat': None,  # Would be filled by geocoder
            'lon': None,
            'formatted_address': loc['text'],
        }
        resolved.append(resolved_loc)
    
    state["resolved_locations"] = resolved
    
    return state


def build_route_request_node(state: FlowState) -> FlowState:
    """
    Build the route request from resolved data.
    
    Args:
        state: Current flow state
    
    Returns:
        Updated state with route request
    """
    resolved = state["resolved_locations"]
    
    origin = None
    destination = None
    waypoints = []
    
    for loc in resolved:
        if loc['type'] == 'origin':
            origin = {
                'text': loc['text'],
                'lat': loc.get('lat'),
                'lon': loc.get('lon'),
            }
        elif loc['type'] == 'destination':
            destination = {
                'text': loc['text'],
                'lat': loc.get('lat'),
                'lon': loc.get('lon'),
            }
        elif loc['type'] == 'waypoint':
            waypoints.append({
                'text': loc['text'],
                'lat': loc.get('lat'),
                'lon': loc.get('lon'),
            })
    
    state["route_request"] = {
        'origin': origin,
        'destination': destination,
        'waypoints': waypoints,
        'preferences': state["preferences"],
        'intent_type': state["intent_type"],
        'confidence': state["confidence"],
    }
    
    state["is_complete"] = True
    
    return state


def handle_error_node(state: FlowState) -> FlowState:
    """
    Handle errors in the flow.
    
    Args:
        state: Current flow state
    
    Returns:
        Updated state with error handled
    """
    state["is_complete"] = True
    
    return state


def should_continue(state: FlowState) -> str:
    """
    Determine the next node in the flow.
    
    Args:
        state: Current flow state
    
    Returns:
        Name of next node
    """
    if state["error"]:
        return FlowNode.HANDLE_ERROR.value
    
    if state["intent_type"] is None:
        return FlowNode.PARSE_INTENT.value
    
    if not state["locations"]:
        return FlowNode.EXTRACT_LOCATIONS.value
    
    if not state["resolved_locations"]:
        return FlowNode.RESOLVE_LOCATIONS.value
    
    if state["route_request"] is None:
        return FlowNode.BUILD_ROUTE_REQUEST.value
    
    return "end"


class IntentFlow:
    """
    Intent processing flow using LangGraph pattern.
    
    This is a simplified implementation. In production,
    use the actual LangGraph library for more features.
    """
    
    def __init__(self):
        """Initialize the intent flow."""
        self.nodes = {
            FlowNode.PARSE_INTENT.value: parse_intent_node,
            FlowNode.EXTRACT_LOCATIONS.value: extract_locations_node,
            FlowNode.RESOLVE_LOCATIONS.value: resolve_locations_node,
            FlowNode.BUILD_ROUTE_REQUEST.value: build_route_request_node,
            FlowNode.HANDLE_ERROR.value: handle_error_node,
        }
    
    def run(
        self,
        input_text: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> FlowState:
        """
        Run the intent processing flow.
        
        Args:
            input_text: User's input text
            context: Optional context
        
        Returns:
            Final flow state
        """
        state = create_initial_state(input_text, context)
        
        max_iterations = 10
        iteration = 0
        
        while not state["is_complete"] and iteration < max_iterations:
            next_node = should_continue(state)
            
            if next_node == "end":
                state["is_complete"] = True
                break
            
            if next_node in self.nodes:
                try:
                    state = self.nodes[next_node](state)
                except Exception as e:
                    state["error"] = str(e)
            
            iteration += 1
        
        return state


def process_navigation_intent(
    text: str,
    context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Convenience function to process a navigation intent.
    
    Args:
        text: User's natural language input
        context: Optional context
    
    Returns:
        Route request dictionary
    """
    flow = IntentFlow()
    final_state = flow.run(text, context)
    
    return {
        'success': final_state["error"] is None,
        'route_request': final_state["route_request"],
        'error': final_state["error"],
    }
