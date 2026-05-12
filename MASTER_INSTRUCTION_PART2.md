# MASTER INSTRUCTION PART 2 — File-by-File Changes

---

## FILE 1: `.env`
ADD this line:
```
GOOGLE_MAPS_API_KEY=YOUR_KEY_HERE
```

---

## FILE 2: `backend/api-server/app/config.py`
Inside class `Config`, after `GEMINI_MODEL` line, ADD:
```python
GOOGLE_MAPS_API_KEY = os.getenv('GOOGLE_MAPS_API_KEY', '')
BACKGROUND_TRAFFIC_REFRESH_SECONDS = int(os.getenv('TRAFFIC_REFRESH_SECONDS', 1800))
```

---

## FILE 3: `backend/api-server/app/services/geocoding_service.py`
FULL REWRITE. Implement this class:

```python
class GeocodingService:
    PLACE_CATEGORIES = {
        "atm","hospital","pharmacy","cafe","coffee","restaurant","food",
        "petrol","fuel","gas station","hotel","police","parking",
        "supermarket","grocery","mall","bank","school","college",
        "bus stop","railway","temple","mosque","church","park",
        "stadium","cinema","library","clinic","doctor"
    }

    def __init__(self):
        self._google_key = os.getenv("GOOGLE_MAPS_API_KEY", "")
        self._place_db = {local jalgaon landmarks dict — keep from original}
        self._place_detail_cache = {}  # place_id -> {lat,lon}
        self._autocomplete_cache = {}  # key -> (expires_ts, results)
        self._user_agent = "RTNAi-Geocoder/1.0"

    def is_place_category(self, query: str) -> bool:
        return query.lower().strip() in self.PLACE_CATEGORIES

    def geocode(self, place_name, city=None, near=None):
        # 1. Check local _place_db first
        # 2. If google key: call Google Geocoding API (region=in, language=en)
        # 3. Fallback: Nominatim search
        # 4. Fallback: city center coords
        # Return: {"lat": float, "lon": float, "name": str, "formatted_address": str}

    def autocomplete(self, query, city=None, limit=8):
        # Cache check first (TTL 600s)
        # 1. Local DB match
        # 2. If google key: Places Autocomplete -> for each result call _get_place_details()
        # 3. Fallback: Nominatim
        # Cache and return results

    def _get_place_details(self, place_id: str) -> dict | None:
        # Check self._place_detail_cache first
        # Call Place Details API: fields=geometry,name,formatted_address
        # Cache result, return {lat, lon, name, formatted_address}

    def reverse_geocode(self, lat, lon):
        # If google key: Google Reverse Geocoding (?latlng=lat,lon)
        # Fallback: Nominatim reverse
        # Return: {"name": str, "address": str, "place_id": str}

    def search_nearby(self, lat, lon, place_type, radius_m=1000):
        # If google key: POST to places.googleapis.com/v1/places:searchNearby
        #   Header: X-Goog-Api-Key, X-Goog-FieldMask
        #   Body: includedTypes from PLACE_TYPE_GOOGLE_MAP[place_type]
        #   Sort results by distance (haversine)
        # Fallback: Nominatim search (approximate)
        # Return: [{"name","lat","lon","distance_m","address","rating"}]

    PLACE_TYPE_GOOGLE_MAP = {
        "atm":["atm"], "hospital":["hospital","doctor"],
        "pharmacy":["pharmacy"], "cafe":["cafe"], "coffee":["cafe"],
        "restaurant":["restaurant"], "petrol":["gas_station"],
        "fuel":["gas_station"], "hotel":["hotel","lodging"],
        "police":["police"], "parking":["parking"],
        "supermarket":["supermarket","grocery_store"],
        "bank":["bank"], "school":["school"], "college":["university"],
    }

    @staticmethod
    def _haversine_m(lat1, lon1, lat2, lon2) -> float:
        # standard haversine, returns meters
```

---

## FILE 4: `backend/api-server/app/services/routing_service.py`
SIGNIFICANT CHANGES to `compute_leg()` and helpers:

```python
import math, os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

class RoutingService:
    def compute_leg(self, start_lat, start_lon, end_lat, end_lon,
                    use_fluid_routing=True, hour_of_day=None):

        hour = hour_of_day if hour_of_day is not None else datetime.now().hour

        # DYNAMIC RADIUS — calculate from actual distance
        dist_m = _haversine_m(start_lat, start_lon, end_lat, end_lon)
        radius_m = max(3000, int(dist_m * 0.65))

        # CHECK PRE-WARMED GRAPH FIRST
        from app.services.graph_warmup import get_warm_graph
        graph = get_warm_graph("jalgaon_maharashtra_india")

        if graph is None:
            # Try loading from disk cache
            try:
                loader = self.engine['loader']
                center_lat = (start_lat + end_lat) / 2
                center_lon = (start_lon + end_lon) / 2
                graph = loader.load_for_area(center_lat, center_lon, radius_m=radius_m)
            except Exception:
                graph = None

        if graph is not None:
            try:
                # GET TRAFFIC CALIBRATION
                from app.services.traffic_state import get_traffic_state
                traffic_state = get_traffic_state()
                traffic_ratio = traffic_state.get("city_traffic_ratio", 1.0)

                loader = self.engine.get('loader') or GraphLoader()
                start_node = loader.find_nearest_node(graph, start_lat, start_lon)
                end_node = loader.find_nearest_node(graph, end_lat, end_lon)

                if use_fluid_routing:
                    fluid_router = FluidRouter(
                        base_weight="length",
                        default_speed_kmh=self.default_speed_kmh,
                    )
                    # PASS BOTH hour_of_day AND traffic_ratio
                    result = fluid_router.compute_fluid_route(
                        graph=graph,
                        start_node=start_node,
                        end_node=end_node,
                        route_type="balanced",
                        hour_of_day=hour,
                        traffic_calibration=traffic_ratio,
                    )
                    # WIRE TUNNEL LOCKING
                    from topology.tunnel_locking import TunnelLocking
                    tl = TunnelLocking()
                    validated_path = tl.validate_path(graph, result.path)
                    if validated_path:
                        result.path = validated_path
                        result.coordinates = fluid_router._path_to_coordinates(graph, validated_path)

                    instructions = self._generate_instructions_bearing(graph, result.path)
                    return {
                        'polyline': result.coordinates,
                        'distance_m': result.total_distance,
                        'duration_s': result.total_time,
                        'instructions': instructions,
                        'routing_engine': 'fluid_osmnx',
                        'traffic_calibration': traffic_ratio,
                        'hour_of_day': hour,
                    }
            except Exception as e:
                logger.warning(f"OSMnx routing failed: {e}, trying Google fallback")

        # FALLBACK: Google Directions API
        google_key = os.getenv("GOOGLE_MAPS_API_KEY", "")
        if google_key:
            try:
                return self._compute_google_directions_leg(
                    start_lat, start_lon, end_lat, end_lon, google_key)
            except Exception as e:
                logger.warning(f"Google Directions fallback failed: {e}")

        # LAST RESORT: straight line
        return self._compute_mock_leg(start_lat, start_lon, end_lat, end_lon)

    def _compute_google_directions_leg(self, slat, slon, elat, elon, key):
        import requests, polyline as pl
        r = requests.get(
            "https://maps.googleapis.com/maps/api/directions/json",
            params={"origin":f"{slat},{slon}","destination":f"{elat},{elon}",
                    "mode":"driving","key":key},
            timeout=8,
        )
        data = r.json()
        if data.get("status") != "OK":
            raise ValueError(f"Directions API: {data.get('status')}")
        leg = data["routes"][0]["legs"][0]
        encoded = data["routes"][0]["overview_polyline"]["points"]
        coords = [[lat, lng] for lat, lng in pl.decode(encoded)]
        steps = leg.get("steps", [])
        instructions = []
        for step in steps:
            raw = step.get("html_instructions", "")
            import re
            text = re.sub(r'<[^>]+>', '', raw).strip()
            if text:
                instructions.append({"type": "maneuver", "text": text,
                                      "distance_m": step["distance"]["value"]})
        return {
            'polyline': coords,
            'distance_m': leg["distance"]["value"],
            'duration_s': leg["duration"]["value"],
            'instructions': instructions,
            'routing_engine': 'google_directions_fallback',
        }

    def _generate_instructions_bearing(self, graph, path):
        """Real turn-by-turn from bearing changes between consecutive nodes."""
        import math
        if len(path) < 2:
            return [{"type":"arrive","text":"Arrive at destination"}]

        def bearing(n1, n2):
            p1 = graph.nodes[n1]; p2 = graph.nodes[n2]
            lat1,lon1 = math.radians(p1['y']), math.radians(p1['x'])
            lat2,lon2 = math.radians(p2['y']), math.radians(p2['x'])
            dlon = lon2 - lon1
            x = math.sin(dlon)*math.cos(lat2)
            y = math.cos(lat1)*math.sin(lat2) - math.sin(lat1)*math.cos(lat2)*math.cos(dlon)
            return (math.degrees(math.atan2(x, y)) + 360) % 360

        def street_name(u, v):
            data = graph.get_edge_data(u, v)
            if data:
                d = list(data.values())[0]
                name = d.get('name','')
                if isinstance(name, list): name = name[0]
                return name or d.get('highway','road')
            return 'road'

        instructions = [{"type":"depart","text":"Start navigation"}]
        for i in range(1, len(path)-1):
            b_in = bearing(path[i-1], path[i])
            b_out = bearing(path[i], path[i+1])
            angle = (b_out - b_in + 360) % 360
            street = street_name(path[i], path[i+1])
            if 30 < angle < 150:
                instructions.append({"type":"turn_right",
                    "text": f"Turn right onto {street}"})
            elif 210 < angle < 330:
                instructions.append({"type":"turn_left",
                    "text": f"Turn left onto {street}"})
        instructions.append({"type":"arrive","text":"You have arrived"})
        return instructions
```

---

## FILE 5: `backend/routing-engine/routing/penalty_model.py`
MODIFY `temporal_penalty_factor()` — add `traffic_calibration` parameter and `condition_factor`:

```python
def temporal_penalty_factor(self, edge_data, hour=None, traffic_calibration=1.0):
    # EXISTING time-of-day profile selection — keep as-is
    active_hour = datetime.now().hour if hour is None else int(hour) % 24
    road_type = edge_data.get('highway', 'unclassified')
    if isinstance(road_type, list): road_type = road_type[0]

    if 7 <= active_hour <= 10:
        profile = self._temporal_profiles['morning_peak']
    elif 17 <= active_hour <= 20:
        profile = self._temporal_profiles['evening_peak']
    else:
        profile = self._temporal_profiles['off_peak']

    road_penalty = float(profile.get(road_type, profile['unclassified']))

    # NEW: Traffic calibration from background Google poll
    # Formula: calibration = 0.5 + (0.5 * city_traffic_ratio)
    # ratio=1.0 → calibration=1.0 (no change)
    # ratio=2.0 → calibration=1.5 (amplify penalties)
    # ratio=0.8 → calibration=0.9 (reduce penalties, light day)
    calibration = 0.5 + (0.5 * max(0.5, min(3.0, traffic_calibration)))
    road_penalty = road_penalty * calibration

    # NEW: OSM surface condition factor
    condition = self._compute_condition_factor(edge_data)
    road_penalty = road_penalty * condition

    # Existing bridge/junction adjustments — keep
    if edge_data.get('bridge') in {'yes', True}: road_penalty *= 1.05
    if edge_data.get('junction') == 'roundabout': road_penalty *= 1.08

    return max(0.60, min(5.0, road_penalty))

def _compute_condition_factor(self, edge_data) -> float:
    surface_map = {
        'asphalt': 1.0, 'concrete': 1.05, 'paved': 1.05,
        'unpaved': 1.4, 'gravel': 1.35, 'dirt': 1.7, 'mud': 2.0,
        'compacted': 1.2, 'fine_gravel': 1.25,
    }
    smoothness_map = {
        'excellent': 0.95, 'good': 1.0, 'intermediate': 1.1,
        'bad': 1.25, 'very_bad': 1.5, 'horrible': 1.8,
    }
    surface = edge_data.get('surface', None)
    smoothness = edge_data.get('smoothness', None)

    factor = surface_map.get(surface, 1.1)  # 1.1 default (India roads)
    factor *= smoothness_map.get(smoothness, 1.0)

    # Wide multi-lane primary roads flow better
    lanes = edge_data.get('lanes', 1)
    try:
        lanes = int(lanes) if not isinstance(lanes, list) else int(lanes[0])
    except (ValueError, TypeError):
        lanes = 1
    road_type = edge_data.get('highway', '')
    if lanes >= 3 and road_type in ('primary', 'trunk', 'motorway'):
        factor *= 0.9

    return round(max(0.8, min(2.5, factor)), 3)
```

MODIFY `estimate_travel_time_seconds()` — add `traffic_calibration` param and pass to `temporal_penalty_factor()`.

---

## FILE 6: `backend/routing-engine/routing/fluid_routing.py`
CHANGES:

1. Add `traffic_calibration: float = 1.0` param to `compute_fluid_route()`
2. Pass it to `_apply_penalties()`
3. In `_apply_penalties()`, pass `traffic_calibration` to `penalty_model.estimate_travel_time_seconds()`
4. REPLACE `nx.shortest_path` with A* using geographic heuristic:

```python
def _find_path(self, graph, start, end, route_type):
    import math
    def geo_heuristic(u, v):
        nu = graph.nodes[u]; nv = graph.nodes[v]
        lat1,lon1 = math.radians(nu.get('y',0)), math.radians(nu.get('x',0))
        lat2,lon2 = math.radians(nv.get('y',0)), math.radians(nv.get('x',0))
        dlat = lat2-lat1; dlon = lon2-lon1
        a = math.sin(dlat/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin(dlon/2)**2
        return 6371000 * 2 * math.asin(math.sqrt(a))
    try:
        return nx.astar_path(graph, start, end,
                             heuristic=geo_heuristic, weight='fluid_weight')
    except nx.NetworkXNoPath:
        return nx.astar_path(graph, start, end,
                             heuristic=geo_heuristic, weight=self.base_weight)
```

5. REPLACE `graph.copy()` with weight function — no copy needed:
```python
# Instead of: G = graph.copy() + writing fluid_weight to G
# Use a closure:
def make_weight_fn(penalty_model, traffic_calibration, hour_of_day,
                   dist_w, time_w, avoid_edges, prefer_edges, base_weight):
    def weight_fn(u, v, data):
        # data is the edge attribute dict for the minimum-key edge
        base = float(data.get(base_weight, 100))
        t = penalty_model.estimate_travel_time_seconds(
            data, hour=hour_of_day, traffic_calibration=traffic_calibration,
            default_speed_kmh=40.0)
        w = dist_w * base + time_w * t
        if avoid_edges and (u,v) in avoid_edges: w *= 10.0
        if prefer_edges and (u,v) in prefer_edges: w *= 0.5
        return w
    return weight_fn
# Pass weight_fn directly to nx.astar_path(weight=weight_fn)
# This eliminates graph.copy() entirely
```

---

## FILE 7: `backend/api-server/app/services/mobile_route_planning_service.py`
CHANGES:

1. Import and use real traffic state:
```python
from app.services.traffic_state import get_traffic_state
```

2. In `plan_route()`, extract hour once:
```python
from datetime import datetime
hour_of_day = datetime.now().hour
```

3. Pass `hour_of_day` to `_build_option()` and then to every `compute_leg()` call.

4. Replace hardcoded `_traffic_ratio()`:
```python
def _get_real_traffic_info(self) -> tuple[float, str, str]:
    state = get_traffic_state()
    ratio = state.get("city_traffic_ratio", 1.0)
    label = state.get("label", "unknown")
    color_map = {"free":"#43A047","light":"#66BB6A","moderate":"#FBC02D",
                 "heavy":"#E53935","severe":"#B71C1C","unknown":"#78909C"}
    return ratio, label, color_map.get(label, "#78909C")
```

5. Use parallel geocoding for multiple waypoints:
```python
from concurrent.futures import ThreadPoolExecutor, as_completed

def _resolve_all_locations(self, source, stops, destination):
    tasks = [("source", source)] + \
            [(f"stop_{i}", s) for i,s in enumerate(stops)] + \
            [("destination", destination)]
    results = {}
    with ThreadPoolExecutor(max_workers=4) as ex:
        futures = {ex.submit(self._resolve_location, v): k for k,v in tasks}
        for f in as_completed(futures):
            key = futures[f]
            results[key] = f.result()
    return results
```

6. Add deduplication for alternative routes:
```python
def _order_signature(self, items):
    return "|".join(round(i["lat"],4).__str__() + "," +
                    round(i["lon"],4).__str__() for i in items)
```

7. Add near-zero distance check:
```python
if self._distance(source_loc["lat"], source_loc["lon"],
                  destination_loc["lat"], destination_loc["lon"]) < 50:
    raise ValueError("Source and destination are less than 50 meters apart.")
```

---

## FILE 8: `backend/api-server/app/api/mobile_compat_api.py`
ADD the benchmark endpoint:

```python
@mobile_bp.route("/debug/fluid-benchmark", methods=["GET"])
def fluid_benchmark():
    """
    Demonstrates Fluid Routing vs Static Routing.
    Shows time saved by fluid routing at current hour vs off-peak.
    Query params: start_lat, start_lon, end_lat, end_lon, hour (optional)
    """
    try:
        slat = float(request.args.get("start_lat", 21.0047))
        slon = float(request.args.get("start_lon", 75.5619))
        elat = float(request.args.get("end_lat", 21.0191))
        elon = float(request.args.get("end_lon", 75.5648))
        hour = int(request.args.get("hour", datetime.now().hour))
    except ValueError:
        return jsonify({"detail": "Invalid coordinates"}), 400

    from app.services.graph_warmup import get_warm_graph
    from app.services.traffic_state import get_traffic_state
    from routing.graph_loader import GraphLoader
    from routing.fluid_routing import FluidRouter
    from routing.penalty_model import PenaltyModel
    import networkx as nx, math

    graph = get_warm_graph("jalgaon_maharashtra_india")
    if graph is None:
        return jsonify({"detail": "Graph not loaded yet. Retry in 30s."}), 503

    loader = GraphLoader()
    start_node = loader.find_nearest_node(graph, slat, slon)
    end_node   = loader.find_nearest_node(graph, elat, elon)
    traffic    = get_traffic_state()

    pm = PenaltyModel()

    # --- STATIC ROUTE (Dijkstra on raw edge length) ---
    static_path = nx.shortest_path(graph, start_node, end_node, weight='length')
    static_time = sum(
        pm.estimate_travel_time_seconds(
            list(graph.get_edge_data(static_path[i], static_path[i+1]).values())[0],
            hour=None, traffic_calibration=1.0)
        for i in range(len(static_path)-1)
    )
    static_dist = sum(
        list(graph.get_edge_data(static_path[i], static_path[i+1]).values())[0].get('length',0)
        for i in range(len(static_path)-1)
    )

    # --- FLUID ROUTE (A* on fluid_weight with traffic calibration) ---
    fr = FluidRouter()
    fluid_result = fr.compute_fluid_route(
        graph=graph, start_node=start_node, end_node=end_node,
        route_type="balanced", hour_of_day=hour,
        traffic_calibration=traffic.get("city_traffic_ratio", 1.0),
    )

    time_saved = static_time - fluid_result.total_time
    pct_saved = (time_saved / max(static_time, 1)) * 100
    dist_overhead = fluid_result.total_distance - static_dist

    return jsonify({
        "test_hour": hour,
        "traffic_state": traffic,
        "static_route": {
            "algorithm": "Dijkstra (static edge length weights)",
            "distance_m": round(static_dist),
            "estimated_time_s": round(static_time),
            "node_count": len(static_path),
        },
        "fluid_route": {
            "algorithm": "A* (multi-factor Pt: time-of-day × traffic_calibration × condition)",
            "distance_m": round(fluid_result.total_distance),
            "estimated_time_s": round(fluid_result.total_time),
            "node_count": len(fluid_result.path),
            "penalties_applied": fluid_result.penalties_applied,
        },
        "comparison": {
            "time_saved_seconds": round(time_saved),
            "time_saved_percent": round(pct_saved, 1),
            "distance_overhead_m": round(dist_overhead),
            "fluid_is_faster": time_saved > 0,
            "conclusion": (
                f"Fluid route is {abs(pct_saved):.1f}% {'faster' if time_saved>0 else 'slower'} "
                f"despite being {abs(dist_overhead):.0f}m "
                f"{'longer' if dist_overhead>0 else 'shorter'}."
            ),
        },
        "graph_info": {
            "nodes": graph.number_of_nodes(),
            "edges": graph.number_of_edges(),
        }
    }), 200
```

---

## NEW FILES TO CREATE

### `backend/api-server/app/services/traffic_state.py`
Implement the in-memory state singleton with thread lock. See Part 1 Section 5.1.

### `backend/api-server/app/services/traffic_poller.py`
Implement background thread. See Part 1 Section 5.3.

### `backend/api-server/app/services/graph_warmup.py`
Implement graph pre-warm. See Part 1 Section 6.

### `backend/api-server/app/services/traffic_calibration.py`
Just the `JALGAON_REFERENCE_ROUTES` list. See Part 1 Section 5.2.

---

## IMPLEMENTATION ORDER

```
Step 1:  .env + config.py                     (5 min)
Step 2:  traffic_state.py                     (10 min)
Step 3:  traffic_calibration.py               (5 min)
Step 4:  traffic_poller.py                    (15 min)
Step 5:  graph_warmup.py                      (10 min)
Step 6:  penalty_model.py changes             (20 min)
Step 7:  fluid_routing.py changes             (25 min)
Step 8:  geocoding_service.py full rewrite    (40 min)
Step 9:  routing_service.py changes           (30 min)
Step 10: mobile_route_planning_service.py     (20 min)
Step 11: Wire poller+warmup in main.py        (10 min)
Step 12: /debug/fluid-benchmark endpoint      (15 min)
```

---

## TESTING CHECKLIST

After implementation, verify each:
- [ ] `GET /health` → 200 OK
- [ ] `POST /map/geocode {"query":"Jalgaon Railway Station"}` → real coords
- [ ] `GET /map/autocomplete?query=jalgaon` → Google Places suggestions
- [ ] `POST /map/reverse-geocode {"lat":21.0047,"lng":75.5619}` → address string
- [ ] `POST /route/plan {"source":"21.0047,75.5619","destination":"Jalgaon Railway Station","stops":[]}` → polyline with real roads
- [ ] `GET /debug/fluid-benchmark?hour=8` → JSON showing fluid route faster than static
- [ ] `GET /debug/fluid-benchmark?hour=14` → off-peak, minimal difference expected
- [ ] `POST /assistant/plan {"input":"go to jalgaon railway station via ATM","source":"21.0047,75.5619"}` → full multi-stop route

---

## CRITICAL WARNINGS

1. Never call Google Directions API inside `compute_leg()` for traffic data. Only use it as a routing fallback when OSMnx fails.
2. Never call Place Details API without checking `_place_detail_cache` first.
3. The `graph.copy()` in fluid_routing.py must be REMOVED and replaced with weight function closure.
4. The background poller MUST start as a daemon thread — it must not block Flask startup.
5. Graph warmup MUST be non-blocking (run in a thread) — Flask must start serving immediately.
6. `_compute_mock_leg()` (straight line) must remain as last resort only — never the first or second choice.
7. Add `polyline` to `requirements.txt` if not already present: `pip install polyline`
