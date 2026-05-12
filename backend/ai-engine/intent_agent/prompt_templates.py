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

    prompt = f"""You are a navigation intent parser for RTNAi, a real-time navigation app.
Parse the user's request and return structured JSON.

User Request: "{text}"
{context_str}

CRITICAL RULE — Place Type vs Named Place:
Some waypoints/destinations are CATEGORY searches (a type of place near the user),
not specific named locations. You MUST classify each location correctly.

PLACE CATEGORIES (resolve_type = "nearby_search"):
These are generic types of places, not specific named locations:
atm, hospital, pharmacy, cafe, coffee shop, restaurant, petrol pump, fuel station,
gas station, hotel, police station, parking, supermarket, grocery store, shopping mall,
bank, school, college, university, bus stop, railway station (generic), temple,
mosque, church, park, stadium, cinema, library, clinic, doctor, mechanic

NAMED PLACES (resolve_type = "geocode"):
These are specific locations with a proper name:
"Jalgaon Railway Station", "D-Mart Jalgaon", "GCE Jalgaon", "Eiffel Tower",
any place with a proper noun name, any address, any coordinates

Return this exact JSON structure:
{{
    "intent_type": "navigate|route_search|multi_stop|nearby_search|traffic_query|unknown",
    "confidence": <0.0-1.0>,
    "origin": {{
        "text": "<location text or 'current_location' if not stated>",
        "resolve_type": "current_location|geocode|nearby_search",
        "place_type": "<only if resolve_type=nearby_search, e.g. 'atm'>"
    }},
    "destination": {{
        "text": "<destination text>",
        "resolve_type": "geocode|nearby_search",
        "place_type": "<only if resolve_type=nearby_search>"
    }},
    "waypoints": [
        {{
            "text": "<waypoint text>",
            "resolve_type": "geocode|nearby_search",
            "place_type": "<only if resolve_type=nearby_search, e.g. 'atm'>",
            "order": <1, 2, 3...>
        }}
    ],
    "preferences": {{
        "route_type": "fastest|shortest|balanced",
        "avoid_highways": false,
        "avoid_tolls": false,
        "avoid_traffic": false
    }}
}}

Examples:
- "go to Jalgaon Railway Station" → destination resolve_type="geocode"
- "go to ATM" → destination resolve_type="nearby_search", place_type="atm"
- "go to jalgaon railway station via ATM" →
    destination resolve_type="geocode",
    waypoints[0] resolve_type="nearby_search" place_type="atm"
- "find nearest hospital" → destination resolve_type="nearby_search", place_type="hospital"

Respond with valid JSON only. No markdown, no explanation."""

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
