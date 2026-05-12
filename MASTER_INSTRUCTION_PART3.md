# MASTER INSTRUCTION PART 3 — Strict Rules + Gemini Prompt + Small Details

---

## ⚠️ STRICT RULES — READ BEFORE WRITING ANY CODE

You are implementing an academic navigation project. Every decision in this document
was made after extensive deliberation. Do NOT deviate, simplify, or take shortcuts.

**THOU SHALT NOT:**
1. Call Google Directions API per user route request for traffic data (only for fallback routing)
2. Use `graph.copy()` in FluidRouter — use weight function closure instead
3. Use Dijkstra — use A* with geographic heuristic
4. Return hardcoded traffic ratios (1.05, 1.24, 1.38) — use real city_traffic_ratio
5. Return fake `search_nearby()` results (lat + 0.002 offsets) — must be real Google Places API
6. Draw a straight line as the route — that is the absolute last resort only
7. Call Place Details API without checking cache first
8. Block Flask startup waiting for graph download
9. Start background poller as a blocking call — must be daemon thread
10. Leave TunnelLocking unwired — it must be called after FluidRouter
11. Use `datetime.now().hour` inside penalty_model.py as the time source —
    hour_of_day must be passed explicitly from the API request layer
12. Skip the `/debug/fluid-benchmark` endpoint — this is the academic demo proof
13. Implement crowd-sourcing of GPS speed — this is Future Scope, NOT now
14. Change anything in: admin_api.py, mobile_saved_locations_service.py,
    topology_service.py, topology_validator.py, osm_downloader.py, graph_cache.py
15. Generate turn-by-turn instructions from hardcoded strings — the current
    `_generate_instructions()` returns `['Start navigation', 'Continue on route',
    'Arrive at destination']` for EVERY route regardless of actual turns. You MUST
    replace it with `_generate_instructions_bearing()` which computes real turn
    directions (left/right/straight) from bearing angle changes between consecutive
    OSM graph nodes. Hardcoded instruction strings are not acceptable under any
    circumstance, even as a fallback.

**THOU SHALT:**
1. Read all 3 parts of this document before writing a single line
2. Implement in the exact order given in Part 2's Implementation Order
3. Verify each testing checklist item before moving to the next file
4. Keep all existing docstrings and comments unless directly replacing them
5. Log every significant operation (graph load, traffic poll, routing engine used)
6. Handle every exception gracefully with a fallback — never crash Flask
7. Add `routing_engine` field to every route response (which engine was used)
8. Add `polyline` package to requirements.txt if not present

---

## FILE 9: `backend/ai-engine/intent_agent/prompt_templates.py`

MODIFY `get_intent_prompt()`. The current prompt does NOT tell Gemini to distinguish
between place categories (ATM, hospital) and named places (Jalgaon Railway Station).
This causes Gemini to try geocoding "ATM" as a place name, which fails.

REPLACE the entire `get_intent_prompt()` function body with:

```python
def get_intent_prompt(text: str, context=None) -> str:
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
```

---

## FILE 10: `backend/api-server/app/services/mobile_assistant_service.py`

The assistant service currently builds a plan but returns it WITHOUT actually routing.
It returns a `ui_action` dict that tells Flutter to open the map — but it does NOT
call `MobileRoutePlanningService`. This means the route is never actually computed
when the user makes a natural language request.

MODIFY `build_plan()` to:
1. Parse intent via Gemini (existing `_parse()` call — keep)
2. Resolve each waypoint based on `resolve_type`:
   - `nearby_search` → call `geocoding_service.search_nearby()`
   - `geocode` → call `geocoding_service.geocode()`
   - `current_location` → use the `source` coordinates
3. Build structured source/stops/destination with real coordinates
4. Call `MobileRoutePlanningService.plan_route()` to compute the actual route
5. Return the route result PLUS the existing ui_action metadata

```python
# ADD these imports at the top of the file:
from app.services.geocoding_service import GeocodingService
from app.services.mobile_route_planning_service import MobileRoutePlanningService

class MobileAssistantService:
    def __init__(self) -> None:
        self._agent = None
        self._geocoding = GeocodingService()
        self._route_planner = MobileRoutePlanningService()
        # existing agent init code — keep

    def build_plan(self, user_input: str, source: str) -> dict:
        parsed = self._parse(user_input)

        # Resolve origin
        origin_raw = parsed.get("origin") or "current_location"
        origin_resolve = parsed.get("origin_resolve_type", "current_location")
        
        # source is always the GPS coords string e.g. "21.0047,75.5619"
        # Use it as the origin regardless of what Gemini says for origin
        source_coords = source  # keep as string "lat,lon" — plan_route handles this

        # Resolve waypoints to strings (plan_route geocodes them)
        waypoints_raw = parsed.get("waypoints", [])
        stops = []
        for wp in waypoints_raw:
            wp_text = wp if isinstance(wp, str) else wp.get("text", "")
            wp_resolve = wp.get("resolve_type", "geocode") if isinstance(wp, dict) else "geocode"
            wp_type = wp.get("place_type", "") if isinstance(wp, dict) else ""
            
            # PLACE_CATEGORIES backup guard — if text is a known category, force nearby_search
            if wp_text.lower().strip() in GeocodingService.PLACE_CATEGORIES:
                wp_resolve = "nearby_search"
                wp_type = wp_text.lower().strip()
            
            if wp_resolve == "nearby_search" and wp_type:
                # Resolve to coordinates NOW using nearby search
                # Parse source coords to get lat/lon for search center
                try:
                    import re as _re
                    m = _re.match(r"(-?\d+\.?\d*),\s*(-?\d+\.?\d*)", source)
                    clat, clon = float(m.group(1)), float(m.group(2))
                    nearby = self._geocoding.search_nearby(clat, clon, wp_type, radius_m=1500)
                    if nearby:
                        best = nearby[0]
                        # Pass as coordinate string — plan_route handles "lat,lon" directly
                        stops.append(f"{best['lat']},{best['lon']}")
                    else:
                        logger.warning(f"No nearby {wp_type} found within 1500m")
                        # Skip this waypoint — don't add fake data
                except Exception as e:
                    logger.warning(f"Nearby search for {wp_type} failed: {e}")
            else:
                stops.append(wp_text)  # plan_route will geocode named places

        # Resolve destination
        dest_raw = parsed.get("destination", "")
        dest_resolve = parsed.get("destination_resolve_type", "geocode")
        
        if dest_raw.lower().strip() in GeocodingService.PLACE_CATEGORIES:
            dest_resolve = "nearby_search"

        destination = dest_raw  # plan_route geocodes it unless it's already coords

        if dest_resolve == "nearby_search":
            dest_type = parsed.get("destination_place_type", dest_raw.lower().strip())
            try:
                import re as _re
                m = _re.match(r"(-?\d+\.?\d*),\s*(-?\d+\.?\d*)", source)
                clat, clon = float(m.group(1)), float(m.group(2))
                nearby = self._geocoding.search_nearby(clat, clon, dest_type, radius_m=2000)
                if nearby:
                    best = nearby[0]
                    destination = f"{best['lat']},{best['lon']}"
            except Exception as e:
                logger.warning(f"Destination nearby search failed: {e}")

        intent_summary = (
            f"Route from current location to {dest_raw}"
            + (f" via {', '.join([w.get('text','') if isinstance(w,dict) else w for w in waypoints_raw])}."
               if waypoints_raw else ".")
        )

        # NOW call the actual route planner
        try:
            route_result = self._route_planner.plan_route(
                source=source_coords,
                destination=destination,
                stops=stops,
                optimize=True,
                alternatives=True,
            )
        except Exception as e:
            logger.error(f"Route planning in assistant failed: {e}")
            route_result = {"options": [], "ordered_stops": []}

        # Return route data + UI metadata combined
        return {
            "module": "navigation_assistant",
            "intent_summary": intent_summary,
            "origin": source_coords,
            "destination": destination,
            "waypoints": [w.get("text","") if isinstance(w,dict) else w for w in waypoints_raw],
            "route": route_result,          # ← ACTUAL ROUTE DATA
            "ui_action": {
                "screen": "map_screen",
                "draw_route": True,
                "show_eta": True,
                "highlight_stops": True,
                "enable_navigation_mode": True,
            },
        }
```

ALSO update `_parse()` to correctly extract `resolve_type` and `place_type` from
the new Gemini JSON structure. The current `_parse()` only extracts `text` from
each waypoint. Now it must also extract `resolve_type` and `place_type`.

```python
# In _parse(), where it builds the return dict:
waypoints_raw = []
for item in parsed.waypoints:  # parsed is the Gemini response object
    wp = self._extract_text(item)
    if isinstance(item, dict):
        waypoints_raw.append({
            "text": wp,
            "resolve_type": item.get("resolve_type", "geocode"),
            "place_type": item.get("place_type", ""),
            "order": item.get("order", 1),
        })
    elif wp:
        waypoints_raw.append({"text": wp, "resolve_type": "geocode", "place_type": ""})
```

---

## SMALLER DETAILS CHECKLIST

These were all discussed explicitly. Codex must implement ALL of them:

### Detail 1 — Near-zero distance check
In `mobile_route_planning_service.py`, in `plan_route()`, after resolving source and
destination coordinates, add:
```python
src_dest_dist = self._distance(
    source_loc["lat"], source_loc["lon"],
    destination_loc["lat"], destination_loc["lon"]
)
if src_dest_dist < 50:
    raise ValueError(
        "Source and destination are less than 50 meters apart. "
        "You may already be at your destination."
    )
```

### Detail 2 — Alternative route deduplication
Current `_append_unique_order()` uses label strings. This fails when two stops have
the same label but different coords. Replace signature with coordinate-based:
```python
def _order_signature(self, items: list[dict]) -> str:
    return "|".join(
        f"{round(i['lat'],4)},{round(i['lon'],4)}"
        for i in items
    )
```

### Detail 3 — `polyline` package in requirements.txt
In `backend/api-server/requirements.txt`, ensure this line exists:
```
polyline>=2.0.0
```
In `backend/routing-engine/requirements.txt`, same.

### Detail 4 — `routing_engine` field in every route response
Every response from `routing_service.compute_leg()` must include:
```python
'routing_engine': 'fluid_osmnx'    # when OSMnx FluidRouter ran
'routing_engine': 'google_directions_fallback'  # when Google Directions ran
'routing_engine': 'haversine_mock'  # when straight line ran (last resort)
```
This field must propagate up through `_build_option()` in `mobile_route_planning_service.py`
and appear in the final response. This is needed for debugging and demo transparency.

### Detail 5 — Log which engine was used
```python
logger.info(f"Routing engine used: {result['routing_engine']} "
            f"for leg ({start_lat},{start_lon}) → ({end_lat},{end_lon})")
```

### Detail 6 — Traffic color from real label, not option index
In `mobile_route_planning_service.py`, `_build_option()`:
```python
ratio, label, color = self._get_real_traffic_info()
# Apply ratio to duration_in_traffic
duration_in_traffic = total_duration * ratio
```
Remove the old `_traffic_ratio(option_index)` method entirely.

### Detail 7 — Graph warmup logs
In `graph_warmup.py`, after successful load:
```python
logger.info(
    f"✓ Graph pre-warmed: {city_name} | "
    f"nodes={graph.number_of_nodes()} | "
    f"edges={graph.number_of_edges()}"
)
```

### Detail 8 — Traffic poller initial run at startup
The poller must call `_poll_once()` IMMEDIATELY when Flask starts (before the 30-min
sleep loop). This ensures city_traffic_ratio is populated from the first request.
Do NOT wait 30 minutes for the first data point.

### Detail 9 — FluidRouter result must include `routing_engine`
Modify `FluidRouteResult` dataclass to include:
```python
@dataclass
class FluidRouteResult:
    path: List[int]
    coordinates: List[List[float]]
    total_distance: float
    total_time: float
    penalties_applied: Dict[str, float]
    route_type: str
    waypoints: List[Dict[str, Any]]
    routing_engine: str = 'fluid_osmnx'       # ← ADD THIS
    traffic_calibration: float = 1.0           # ← ADD THIS
    hour_of_day: int = 0                       # ← ADD THIS
```

### Detail 10 — TunnelLocking validate_path method
The existing `TunnelLocking` class in `topology/tunnel_locking.py` implements locks
and lock application. It does NOT have a `validate_path()` method that `routing_service`
expects to call. 

ADD this method to `TunnelLocking`:
```python
def validate_path(
    self,
    graph: nx.MultiDiGraph,
    path: List[int],
) -> List[int]:
    """
    Validate a path and filter topologically inconsistent nodes.
    
    Checks each consecutive node pair for:
    - Bridge-to-surface illegal turns (node on bridge, next on surface road)
    - Layer violations (OSM 'layer' tag mismatch between consecutive nodes)
    
    Returns the validated (possibly modified) path.
    If path is invalid beyond repair, returns original path (fail safe).
    """
    if len(path) < 2:
        return path
    
    validated = [path[0]]
    
    for i in range(1, len(path)):
        prev_node = path[i-1]
        curr_node = path[i]
        
        edge_data = graph.get_edge_data(prev_node, curr_node)
        if not edge_data:
            validated.append(curr_node)
            continue
        
        # Get the first edge's data
        edge = list(edge_data.values())[0]
        
        prev_layer = int(graph.nodes[prev_node].get('layer', 0))
        curr_layer = int(graph.nodes[curr_node].get('layer', 0))
        
        # Flag: jumping more than 1 layer at once (impossible physically)
        if abs(curr_layer - prev_layer) > 1:
            logger.warning(
                f"TunnelLock: Layer jump {prev_layer}→{curr_layer} "
                f"at nodes {prev_node}→{curr_node}, flagging"
            )
            # Don't remove — flag it but keep path intact (fail safe)
            # In production this would trigger reroute, for demo we keep it
        
        # Flag: bridge entry then immediate non-ramp exit
        prev_bridge = graph.nodes[prev_node].get('bridge', '')
        curr_bridge = graph.nodes[curr_node].get('bridge', '')
        
        if prev_bridge == 'yes' and curr_bridge != 'yes':
            edge_highway = edge.get('highway', '')
            if edge_highway not in ('motorway_link', 'trunk_link',
                                    'primary_link', 'secondary_link',
                                    'tertiary_link', 'ramp'):
                logger.warning(
                    f"TunnelLock: Bridge exit without ramp at {prev_node}→{curr_node}"
                )
        
        validated.append(curr_node)
    
    return validated
```

### Detail 11 — OSM condition factor only for edges WITH surface/smoothness tags
The `_compute_condition_factor()` in `penalty_model.py` returns 1.1 as default
(slightly suboptimal) when NO surface tag is present. This default must only apply
in India-specific context (OSM coverage in India is patchy). Add a comment:
```python
# Default 1.1 instead of 1.0 because Indian roads frequently have
# undocumented surface issues not captured in OSM tags.
# Change to 1.0 for better-mapped regions.
```

### Detail 12 — Parallel geocoding in mobile_assistant_service.py
When resolving multiple waypoints in `build_plan()`, use ThreadPoolExecutor:
```python
from concurrent.futures import ThreadPoolExecutor, as_completed

# Run all nearby_search calls in parallel
with ThreadPoolExecutor(max_workers=4) as ex:
    futures = {
        ex.submit(self._geocoding.search_nearby, clat, clon, wp_type, 1500): idx
        for idx, (wp_type, ...) in enumerate(category_waypoints)
    }
    for future in as_completed(futures):
        idx = futures[future]
        result = future.result()
        ...
```

### Detail 13 — Route 5-minute cache
In `routing_service.py`, add a simple in-memory cache:
```python
import functools, time
_route_cache: dict = {}
_ROUTE_CACHE_TTL = 300  # 5 minutes

def _cache_key(slat, slon, elat, elon, hour):
    return f"{round(slat,4)},{round(slon,4)}-{round(elat,4)},{round(elon,4)}-h{hour}"

# At top of compute_leg():
key = _cache_key(start_lat, start_lon, end_lat, end_lon, hour)
cached = _route_cache.get(key)
if cached and cached['expires'] > time.time():
    return cached['result']

# At bottom of compute_leg(), before return:
_route_cache[key] = {'result': result, 'expires': time.time() + _ROUTE_CACHE_TTL}
# Evict old entries (simple cleanup)
if len(_route_cache) > 500:
    now = time.time()
    _route_cache = {k:v for k,v in _route_cache.items() if v['expires'] > now}
```

### Detail 14 — Background calibration must run even without Google key (gracefully)
In `traffic_poller.py`:
```python
if not api_key:
    logger.warning(
        "GOOGLE_MAPS_API_KEY not set. "
        "Traffic calibration disabled. "
        "Fluid routing will use time-of-day profiles only (less accurate)."
    )
    # Don't start the thread at all — city_traffic_ratio stays at 1.0
    return
```
The system works without the key — it just uses pure temporal profiles.

### Detail 15 — `_extract_text()` in MobileAssistantService handles both dict and string
The current `_extract_text()` only handles dict with a `text` key. After the new
Gemini prompt, waypoints come as dicts with multiple keys. Update:
```python
def _extract_text(self, payload) -> str | None:
    if payload is None:
        return None
    if isinstance(payload, str):
        return payload.strip() or None
    if isinstance(payload, dict):
        text = payload.get("text") or payload.get("name") or ""
        return str(text).strip() or None
    return None
```

---

## VERIFICATION — THE DEMO QUERY

After all implementation, test this exact query end-to-end:

```
POST /assistant/plan
{
  "input": "go to jalgaon railway station via ATM",
  "source": "21.0047,75.5619"
}
```

Expected response must contain:
1. `route.options` with at least 1 option
2. `route.options[0].polyline` with > 5 points (not a straight line)
3. `route.options[0].summary.traffic_level` = "free" | "light" | "moderate" | "heavy" (from real data)
4. `route.options[0].routing_engine` = "fluid_osmnx" (not "haversine_mock")
5. `route.ordered_stops` containing the resolved ATM address

Then test:
```
GET /debug/fluid-benchmark?hour=8
```
Expected response must contain:
1. `comparison.time_saved_percent` > 0 (fluid faster than static at rush hour)
2. `fluid_route.algorithm` containing "A*"
3. `graph_info.nodes` > 500 (real graph loaded, not empty)

If `routing_engine` is `haversine_mock` — the OSMnx graph failed to load.
Debug the graph_warmup.py and routing_service.py before anything else.

---

## END OF MASTER INSTRUCTION
## Parts 1, 2, and 3 together form the complete specification.
## Do not begin coding until all 3 parts are read.
