"""
Prompt Templates Module

Templates for various AI agent prompts.
"""

from typing import Optional, Dict, Any


def get_intent_prompt(
    text: str,
    context: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Get prompt for intent parsing.
    
    Args:
        text: User's input text
        context: Optional context (location, history, etc.)
    
    Returns:
        Formatted prompt string
    """
    context_str = ""
    if context:
        if context.get('current_location'):
            loc = context['current_location']
            context_str += f"User's current location: {loc.get('lat')}, {loc.get('lon')}\n"
        if context.get('city'):
            context_str += f"User is in: {context['city']}\n"
        if context.get('time_of_day'):
            context_str += f"Current time: {context['time_of_day']}\n"
    
    prompt = f"""You are a navigation intent parser for a real-time navigation app called RTNAi.
Parse the following user request and extract navigation intent information.

User Request: "{text}"

{context_str}

Extract and return a JSON object with the following structure:
{{
    "intent_type": "navigate|route_search|multi_stop|nearby_search|traffic_query|preference_set|unknown",
    "confidence": <0.0-1.0>,
    "origin": {{
        "text": "<location text or 'current location' if not specified>",
        "type": "address|place|coordinates|current_location"
    }},
    "destination": {{
        "text": "<destination text>",
        "type": "address|place|coordinates"
    }},
    "waypoints": [
        {{
            "text": "<waypoint text>",
            "type": "address|place|coordinates",
            "order": <1, 2, 3...>
        }}
    ],
    "preferences": {{
        "route_type": "fastest|shortest|balanced|scenic",
        "avoid_highways": <true|false>,
        "avoid_tolls": <true|false>,
        "avoid_traffic": <true|false>,
        "arrive_by": "<time if specified>",
        "depart_at": "<time if specified>"
    }},
    "entities": {{
        "time_mentions": ["<any time references>"],
        "location_mentions": ["<all location mentions>"]
    }}
}}

Important:
- If origin is not specified, assume "current location"
- Use "unknown" intent_type only if you cannot determine the user's intent
- Confidence should reflect how certain you are about the parsing
- Extract all waypoints in order of mention
- Identify preferences like "fastest route", "avoid highways", etc.

Respond with valid JSON only."""

    return prompt


def get_entity_extraction_prompt(text: str) -> str:
    """
    Get prompt for named entity extraction.
    
    Args:
        text: Text to extract entities from
    
    Returns:
        Formatted prompt string
    """
    return f"""Extract named entities from the following navigation-related text.

Text: "{text}"

Identify and categorize:
1. LOCATION - Places, addresses, landmarks, cities
2. TIME - Time references, durations
3. DIRECTION - Cardinal directions, relative directions
4. PREFERENCE - Route preferences, avoidances

Return as JSON:
{{
    "entities": [
        {{
            "text": "<entity text>",
            "type": "LOCATION|TIME|DIRECTION|PREFERENCE",
            "start": <character start index>,
            "end": <character end index>
        }}
    ]
}}

Respond with valid JSON only."""


def get_disambiguation_prompt(
    text: str,
    candidates: list,
) -> str:
    """
    Get prompt for location disambiguation.
    
    Args:
        text: Original user text
        candidates: List of possible location matches
    
    Returns:
        Formatted prompt string
    """
    candidates_str = "\n".join([
        f"{i+1}. {c.get('name', 'Unknown')} - {c.get('address', '')}"
        for i, c in enumerate(candidates)
    ])
    
    return f"""The user mentioned a location that has multiple possible matches.

User text: "{text}"

Possible matches:
{candidates_str}

Based on the context, which location is most likely intended?
Return the number of the best match, or 0 if none seem appropriate.

Format:
{{
    "selected": <number>,
    "confidence": <0.0-1.0>,
    "reasoning": "<brief explanation>"
}}

Respond with valid JSON only."""


def get_route_description_prompt(
    route_data: Dict[str, Any],
) -> str:
    """
    Get prompt for generating natural language route description.
    
    Args:
        route_data: Route information dictionary
    
    Returns:
        Formatted prompt string
    """
    return f"""Generate a natural, conversational description of this route.

Route Data:
- Distance: {route_data.get('distance_km', 0):.1f} km
- Duration: {route_data.get('duration_min', 0):.0f} minutes
- Origin: {route_data.get('origin', {}).get('name', 'Start')}
- Destination: {route_data.get('destination', {}).get('name', 'End')}
- Via: {', '.join([w.get('name', '') for w in route_data.get('waypoints', [])])}
- Road types: {', '.join(route_data.get('road_types', []))}

Generate a 2-3 sentence description that:
1. Summarizes the route in a friendly way
2. Mentions key roads or landmarks if available
3. Notes any special conditions (traffic, construction, etc.)

Respond with just the description text, no JSON."""


def get_clarification_prompt(
    text: str,
    missing_info: list,
) -> str:
    """
    Get prompt for generating clarification questions.
    
    Args:
        text: Original user text
        missing_info: List of missing information types
    
    Returns:
        Formatted prompt string
    """
    missing_str = ", ".join(missing_info)
    
    return f"""The user made a navigation request but some information is unclear or missing.

User request: "{text}"
Missing information: {missing_str}

Generate a helpful, conversational question to get the missing information.
The question should:
1. Be brief and clear
2. Reference what the user already said
3. Ask for only one piece of information at a time

Respond with just the question text."""


def get_preference_extraction_prompt(text: str) -> str:
    """
    Get prompt for extracting route preferences.
    
    Args:
        text: User input text
    
    Returns:
        Formatted prompt string
    """
    return f"""Analyze this navigation request and extract any route preferences.

User request: "{text}"

Identify preferences in these categories:
- route_type: fastest, shortest, balanced, scenic, economical
- avoid: highways, tolls, ferries, unpaved, traffic
- prefer: highways, scenic_routes, less_turns
- vehicle: car, motorcycle, truck, bicycle, walking
- time_constraint: arrive_by, depart_at (with time value)

Return as JSON:
{{
    "preferences": {{
        "route_type": "<type or null>",
        "avoid": ["<list of avoidances>"],
        "prefer": ["<list of preferences>"],
        "vehicle": "<vehicle type or 'car'>",
        "time_constraint": {{
            "type": "arrive_by|depart_at|null",
            "value": "<time string or null>"
        }}
    }},
    "confidence": <0.0-1.0>
}}

Respond with valid JSON only."""
