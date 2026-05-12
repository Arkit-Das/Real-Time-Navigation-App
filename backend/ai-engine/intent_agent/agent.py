"""
Intent Agent Module

Main agent for understanding navigation intents from natural language.
"""

import json
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from enum import Enum


class IntentType(Enum):
    """Types of navigation intents."""
    
    NAVIGATE = "navigate"
    ROUTE_SEARCH = "route_search"
    MULTI_STOP = "multi_stop"
    NEARBY_SEARCH = "nearby_search"
    TRAFFIC_QUERY = "traffic_query"
    PREFERENCE_SET = "preference_set"
    UNKNOWN = "unknown"


@dataclass
class ParsedIntent:
    """Result of intent parsing."""
    
    intent_type: IntentType
    confidence: float
    origin: Optional[Dict[str, Any]] = None
    destination: Optional[Dict[str, Any]] = None
    waypoints: List[Dict[str, Any]] = field(default_factory=list)
    preferences: Dict[str, Any] = field(default_factory=dict)
    raw_text: str = ""
    entities: Dict[str, Any] = field(default_factory=dict)


class NavigationIntentAgent:
    """
    AI Agent for understanding natural language navigation requests.
    
    Parses user queries to extract:
    - Origin and destination locations
    - Intermediate waypoints
    - Time constraints
    - Route preferences (avoid highways, prefer scenic routes, etc.)
    """
    
    def __init__(
        self,
        use_llm: bool = True,
        fallback_to_rules: bool = True,
    ):
        """
        Initialize the intent agent.
        
        Args:
            use_llm: Whether to use LLM for parsing
            fallback_to_rules: Whether to fall back to rule-based parsing
        """
        self.use_llm = use_llm
        self.fallback_to_rules = fallback_to_rules
        
        # LLM client (lazy loaded)
        self._llm_client = None
        
        # Rule-based patterns
        self._init_patterns()
    
    def parse(self, text: str, context: Optional[Dict] = None) -> ParsedIntent:
        """
        Parse a natural language navigation request.
        
        Args:
            text: User's natural language input
            context: Optional context (current location, history, etc.)
        
        Returns:
            ParsedIntent with extracted information
        """
        text = text.strip()
        
        if not text:
            return ParsedIntent(
                intent_type=IntentType.UNKNOWN,
                confidence=0.0,
                raw_text=text,
            )
        
        # Try LLM parsing first
        if self.use_llm:
            try:
                result = self._parse_with_llm(text, context)
                if result.confidence > 0.7:
                    return result
            except Exception as e:
                print(f"LLM parsing failed: {e}")
        
        # Fall back to rule-based parsing
        if self.fallback_to_rules:
            return self._parse_with_rules(text, context)
        
        return ParsedIntent(
            intent_type=IntentType.UNKNOWN,
            confidence=0.0,
            raw_text=text,
        )
    
    def extract_locations(self, text: str) -> List[Dict[str, Any]]:
        """
        Extract location mentions from text.
        
        Args:
            text: Text to extract locations from
        
        Returns:
            List of location dictionaries
        """
        locations = []
        
        # Simple pattern-based extraction
        # In production, this would use NER or LLM
        
        # Check for "from X to Y" pattern
        if " to " in text.lower():
            parts = text.lower().split(" to ")
            
            # Extract origin
            origin_text = parts[0]
            for prefix in ["navigate from ", "go from ", "take me from ", "from "]:
                if origin_text.startswith(prefix):
                    origin_text = origin_text[len(prefix):]
                    break
            
            if origin_text:
                locations.append({
                    'type': 'origin',
                    'text': origin_text.strip(),
                    'resolved': False,
                })
            
            # Extract destination and waypoints
            remaining = parts[1:]
            for i, part in enumerate(remaining):
                # Check for "via" waypoints
                if " via " in part:
                    via_parts = part.split(" via ")
                    locations.append({
                        'type': 'destination' if i == len(remaining) - 1 else 'waypoint',
                        'text': via_parts[0].strip(),
                        'resolved': False,
                    })
                    for via in via_parts[1:]:
                        locations.append({
                            'type': 'waypoint',
                            'text': via.strip(),
                            'resolved': False,
                        })
                else:
                    locations.append({
                        'type': 'destination' if i == len(remaining) - 1 else 'waypoint',
                        'text': part.strip(),
                        'resolved': False,
                    })
        
        return locations
    
    def extract_preferences(self, text: str) -> Dict[str, Any]:
        """
        Extract route preferences from text.
        
        Args:
            text: Text to extract preferences from
        
        Returns:
            Dictionary of preferences
        """
        preferences = {}
        text_lower = text.lower()
        
        # Avoid patterns
        avoid_keywords = {
            'highways': ['avoid highway', 'no highway', 'without highway'],
            'tolls': ['avoid toll', 'no toll', 'without toll', 'free route'],
            'traffic': ['avoid traffic', 'less traffic', 'no congestion'],
        }
        
        for pref, keywords in avoid_keywords.items():
            for keyword in keywords:
                if keyword in text_lower:
                    preferences[f'avoid_{pref}'] = True
                    break
        
        # Prefer patterns
        prefer_keywords = {
            'fastest': ['fastest', 'quickest', 'minimum time'],
            'shortest': ['shortest', 'minimum distance'],
            'scenic': ['scenic', 'beautiful', 'nice view'],
        }
        
        for pref, keywords in prefer_keywords.items():
            for keyword in keywords:
                if keyword in text_lower:
                    preferences['route_type'] = pref
                    break
        
        # Time constraints
        time_keywords = [
            ('arrive_by', ['arrive by', 'reach by', 'get there by']),
            ('depart_at', ['leave at', 'depart at', 'start at']),
        ]
        
        for pref_name, keywords in time_keywords:
            for keyword in keywords:
                if keyword in text_lower:
                    preferences['has_time_constraint'] = True
                    preferences['time_constraint_type'] = pref_name
                    break
        
        return preferences
    
    def _init_patterns(self):
        """Initialize rule-based patterns."""
        self.navigate_patterns = [
            "navigate to",
            "take me to",
            "go to",
            "directions to",
            "how to get to",
            "route to",
            "drive to",
            "walk to",
        ]
        
        self.search_patterns = [
            "find",
            "search for",
            "where is",
            "locate",
            "look for",
        ]
        
        self.nearby_patterns = [
            "nearby",
            "near me",
            "around here",
            "close by",
            "in this area",
        ]
    
    def _parse_with_llm(
        self,
        text: str,
        context: Optional[Dict],
    ) -> ParsedIntent:
        """Parse using LLM."""
        from .gemini_client import GeminiClient
        from .prompt_templates import get_intent_prompt
        
        if self._llm_client is None:
            self._llm_client = GeminiClient()
        
        prompt = get_intent_prompt(text, context)
        response = self._llm_client.generate(prompt)
        
        return self._parse_llm_response(response, text)
    
    def _parse_llm_response(
        self,
        response: str,
        original_text: str,
    ) -> ParsedIntent:
        """Parse LLM response into ParsedIntent."""
        try:
            data = json.loads(response)
            intent_type = IntentType(data.get('intent_type', 'unknown'))

            # Defensive validation: if LLM returned obvious placeholders or
            # failed to extract explicit entities (e.g., destination == "destination"),
            # treat as low-confidence so calling code falls back to rule-based parser.
            dest = data.get('destination')
            waypoints = data.get('waypoints', []) or []
            confidence = float(data.get('confidence', 0.5) or 0.0)

            # Normalize simple placeholder checks
            bad_dest = False
            if isinstance(dest, str):
                if dest.strip().lower() in ('destination', 'unknown', 'place'):
                    bad_dest = True
            elif isinstance(dest, dict):
                text_val = str(dest.get('text') or dest.get('name') or '').strip().lower()
                if text_val in ('destination', 'unknown', 'place', ''):
                    bad_dest = True
            elif dest is None:
                bad_dest = True

            # If user text contains indicators of via/waypoints but LLM found none,
            # downgrade confidence.
            if (' via ' in original_text.lower() or ' through ' in original_text.lower()) and not waypoints:
                confidence = min(confidence, 0.2)

            if bad_dest:
                confidence = min(confidence, 0.2)

            return ParsedIntent(
                intent_type=intent_type,
                confidence=confidence,
                origin=data.get('origin'),
                destination=data.get('destination'),
                waypoints=waypoints,
                preferences=data.get('preferences', {}),
                raw_text=original_text,
                entities=data.get('entities', {}),
            )
        except (json.JSONDecodeError, ValueError):
            return ParsedIntent(
                intent_type=IntentType.UNKNOWN,
                confidence=0.0,
                raw_text=original_text,
            )
    
    def _parse_with_rules(
        self,
        text: str,
        context: Optional[Dict],
    ) -> ParsedIntent:
        """Parse using rule-based approach."""
        text_lower = text.lower()
        
        # Determine intent type
        intent_type = IntentType.UNKNOWN
        confidence = 0.5
        
        # Check for navigation intent
        for pattern in self.navigate_patterns:
            if pattern in text_lower:
                intent_type = IntentType.NAVIGATE
                confidence = 0.8
                break
        
        # Check for search intent
        if intent_type == IntentType.UNKNOWN:
            for pattern in self.search_patterns:
                if pattern in text_lower:
                    # Check if nearby search
                    for nearby in self.nearby_patterns:
                        if nearby in text_lower:
                            intent_type = IntentType.NEARBY_SEARCH
                            confidence = 0.75
                            break
                    if intent_type == IntentType.UNKNOWN:
                        intent_type = IntentType.ROUTE_SEARCH
                        confidence = 0.7
                    break
        
        # Check for multi-stop
        if " then " in text_lower or " and then " in text_lower:
            intent_type = IntentType.MULTI_STOP
            confidence = 0.85
        elif text_lower.count(" to ") > 1:
            intent_type = IntentType.MULTI_STOP
            confidence = 0.8
        
        # Extract locations
        locations = self.extract_locations(text)
        
        origin = None
        destination = None
        waypoints = []
        
        for loc in locations:
            if loc['type'] == 'origin':
                origin = loc
            elif loc['type'] == 'destination':
                destination = loc
            else:
                waypoints.append(loc)
        
        # Extract preferences
        preferences = self.extract_preferences(text)
        
        return ParsedIntent(
            intent_type=intent_type,
            confidence=confidence,
            origin=origin,
            destination=destination,
            waypoints=waypoints,
            preferences=preferences,
            raw_text=text,
        )
