"""
Test Intent Agent

Unit tests for the AI intent parsing engine.
"""

import pytest
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend', 'ai-engine'))


class TestNavigationIntentAgent:
    """Tests for the navigation intent agent."""
    
    def test_parse_simple_navigation(self):
        """Test parsing simple navigation request."""
        from intent_agent.agent import NavigationIntentAgent, IntentType
        
        agent = NavigationIntentAgent(use_llm=False)
        result = agent.parse("Navigate to the airport")
        
        assert result.intent_type == IntentType.NAVIGATE
        assert result.confidence > 0.5
    
    def test_parse_from_to(self):
        """Test parsing 'from X to Y' pattern."""
        from intent_agent.agent import NavigationIntentAgent
        
        agent = NavigationIntentAgent(use_llm=False)
        result = agent.parse("Take me from home to office")
        
        assert result.origin is not None
        assert result.destination is not None
        assert 'home' in result.origin.get('text', '').lower()
        assert 'office' in result.destination.get('text', '').lower()
    
    def test_parse_multi_stop(self):
        """Test parsing multi-stop route."""
        from intent_agent.agent import NavigationIntentAgent, IntentType
        
        agent = NavigationIntentAgent(use_llm=False)
        result = agent.parse("Go to bank then to grocery store")
        
        assert result.intent_type == IntentType.MULTI_STOP
    
    def test_parse_empty_text(self):
        """Test parsing empty text."""
        from intent_agent.agent import NavigationIntentAgent, IntentType
        
        agent = NavigationIntentAgent(use_llm=False)
        result = agent.parse("")
        
        assert result.intent_type == IntentType.UNKNOWN
        assert result.confidence == 0.0
    
    def test_extract_locations(self):
        """Test location extraction."""
        from intent_agent.agent import NavigationIntentAgent
        
        agent = NavigationIntentAgent(use_llm=False)
        locations = agent.extract_locations("Go from home to office via bank")
        
        assert len(locations) >= 2  # At least origin and destination
        
        types = [loc['type'] for loc in locations]
        assert 'origin' in types or 'destination' in types
    
    def test_extract_preferences(self):
        """Test preference extraction."""
        from intent_agent.agent import NavigationIntentAgent
        
        agent = NavigationIntentAgent(use_llm=False)
        
        prefs = agent.extract_preferences("Take the fastest route avoiding highways")
        
        assert prefs.get('route_type') == 'fastest' or prefs.get('avoid_highways')
    
    def test_extract_avoid_tolls(self):
        """Test toll avoidance extraction."""
        from intent_agent.agent import NavigationIntentAgent
        
        agent = NavigationIntentAgent(use_llm=False)
        
        prefs = agent.extract_preferences("Navigate to airport no toll roads")
        
        assert prefs.get('avoid_tolls', False)


class TestPromptTemplates:
    """Tests for prompt templates."""
    
    def test_intent_prompt_generation(self):
        """Test intent prompt is generated correctly."""
        from intent_agent.prompt_templates import get_intent_prompt
        
        prompt = get_intent_prompt("Navigate to airport")
        
        assert "Navigate to airport" in prompt
        assert "intent_type" in prompt
        assert "JSON" in prompt
    
    def test_intent_prompt_with_context(self):
        """Test intent prompt with context."""
        from intent_agent.prompt_templates import get_intent_prompt
        
        context = {
            'current_location': {'lat': 21.0, 'lon': 75.0},
            'city': 'Jalgaon',
        }
        
        prompt = get_intent_prompt("Go to office", context)
        
        assert "Go to office" in prompt
        assert "Jalgaon" in prompt or "21.0" in prompt
    
    def test_entity_extraction_prompt(self):
        """Test entity extraction prompt."""
        from intent_agent.prompt_templates import get_entity_extraction_prompt
        
        prompt = get_entity_extraction_prompt("Take me to the airport at 5pm")
        
        assert "airport at 5pm" in prompt
        assert "LOCATION" in prompt
        assert "TIME" in prompt


class TestToolRouter:
    """Tests for the tool router."""
    
    def test_get_tool_definitions(self):
        """Test getting tool definitions."""
        from intent_agent.tool_router import ToolRouter
        
        router = ToolRouter()
        definitions = router.get_tool_definitions()
        
        assert len(definitions) > 0
        assert any(d['name'] == 'geocode' for d in definitions)
    
    def test_route_geocode_tool(self):
        """Test routing geocode tool."""
        from intent_agent.tool_router import ToolRouter, ToolCall, ToolType
        
        router = ToolRouter()
        
        call = ToolCall(
            tool_type=ToolType.GEOCODE,
            parameters={'address': 'Jalgaon Railway Station'},
        )
        
        result = router.route(call)
        
        assert result.success
        assert 'lat' in result.data
        assert 'lon' in result.data
    
    def test_route_unknown_tool(self):
        """Test routing unknown tool."""
        from intent_agent.tool_router import ToolRouter, ToolCall, ToolType
        
        router = ToolRouter()
        
        # Create a call with a valid type but remove it from registry
        router.tools.clear()
        
        call = ToolCall(
            tool_type=ToolType.GEOCODE,
            parameters={'address': 'test'},
        )
        
        result = router.route(call)
        
        assert not result.success
        assert result.error is not None
    
    def test_route_missing_required_param(self):
        """Test routing with missing required parameter."""
        from intent_agent.tool_router import ToolRouter, ToolCall, ToolType
        
        router = ToolRouter()
        
        call = ToolCall(
            tool_type=ToolType.REVERSE_GEOCODE,
            parameters={'lat': 21.0},  # Missing 'lon'
        )
        
        result = router.route(call)
        
        assert not result.success
        assert 'lon' in result.error.lower()


class TestLangGraphFlow:
    """Tests for LangGraph flow."""
    
    def test_create_initial_state(self):
        """Test initial state creation."""
        from intent_agent.langgraph_flow import create_initial_state
        
        state = create_initial_state("Navigate to airport")
        
        assert state['input_text'] == "Navigate to airport"
        assert state['is_complete'] == False
        assert state['intent_type'] is None
    
    def test_parse_intent_node(self):
        """Test parse intent node."""
        from intent_agent.langgraph_flow import create_initial_state, parse_intent_node
        
        state = create_initial_state("Take me to the hospital")
        state = parse_intent_node(state)
        
        assert state['intent_type'] is not None
        assert state['confidence'] > 0
    
    def test_intent_flow_run(self):
        """Test complete flow execution."""
        from intent_agent.langgraph_flow import IntentFlow
        
        flow = IntentFlow()
        final_state = flow.run("Navigate from home to office")
        
        assert final_state['is_complete']
        assert final_state['route_request'] is not None
    
    def test_process_navigation_intent(self):
        """Test convenience function."""
        from intent_agent.langgraph_flow import process_navigation_intent
        
        result = process_navigation_intent("Go to airport")
        
        assert result['success']
        assert result['route_request'] is not None


class TestGeminiClient:
    """Tests for Gemini client (mock mode)."""
    
    def test_mock_generate(self):
        """Test mock generation without API key."""
        from intent_agent.gemini_client import GeminiClient
        
        # Don't set API key to use mock
        client = GeminiClient(api_key=None)
        
        response = client.generate("Test prompt")
        
        assert response is not None
        assert len(response) > 0
    
    def test_generate_json(self):
        """Test JSON generation."""
        from intent_agent.gemini_client import GeminiClient
        
        client = GeminiClient(api_key=None)
        
        result = client.generate_json("Return a simple JSON")
        
        assert isinstance(result, dict)
    
    def test_count_tokens(self):
        """Test token counting."""
        from intent_agent.gemini_client import GeminiClient
        
        client = GeminiClient(api_key=None)
        
        count = client.count_tokens("This is a test sentence.")
        
        assert count > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
