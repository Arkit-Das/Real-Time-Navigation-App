# MASTER IMPLEMENTATION INSTRUCTION — RTNA Fluid Routing
## For GPT-5.2 Codex · Part 1 of 2

---

## 0. HOW TO USE THIS DOCUMENT

Read both Part 1 and Part 2 fully before writing a single line of code.
Do NOT implement anything partially. Every section builds on the previous.
When in doubt about a design decision, refer back to Section 3 (Architecture Decisions).
All file paths are relative to `d:\FInal\` (the project root).

---

## 1. PROJECT IDENTITY

**App Name:** RTNAi — Real Time Navigation App  
**Stack:** Flutter (frontend) + Python Flask (backend) + OSMnx/NetworkX (routing engine)  
**Academic Context:** Final year BE Computer Engineering project. The Fluid Routing algorithm is the core academic contribution and MUST be demonstrably working.  
**Primary Goal of This Implementation:** Replace broken third-party APIs (OSM Nominatim) with Google Maps Platform, implement real multi-factor Fluid Routing, and produce a working demo.

---

## 2. COMPLETE CODEBASE MAP

### 2.1 Directory Structure

```
d:\FInal\
├── .env                                          ← API keys (3 lines currently)
├── .env.example                                  ← template
├── backend/
│   ├── api-server/
│   │   └── app/
│   │       ├── config.py                         ← Flask config class
│   │       ├── main.py                           ← Flask app factory
│   │       ├── runtime_control.py                ← tuning params
│   │       ├── api/
│   │       │   ├── mobile_compat_api.py          ← ALL Flask route handlers
│   │       │   └── admin_api.py                  ← admin endpoints (DO NOT TOUCH)
│   │       ├── services/
│   │       │   ├── geocoding_service.py          ← BROKEN (Nominatim, fake nearby)
│   │       │   ├── routing_service.py            ← BROKEN (straight-line mock)
│   │       │   ├── mobile_route_planning_service.py ← BROKEN (hardcoded traffic)
│   │       │   ├── mobile_assistant_service.py   ← Gemini intent parsing
│   │       │   ├── mobile_saved_locations_service.py ← DO NOT TOUCH
│   │       │   └── topology_service.py           ← DO NOT TOUCH
│   │       └── utils/
│   │           └── logger.py                     ← DO NOT TOUCH
│   └── routing-engine/
│       ├── graph/
│       │   ├── graph_loader.py                   ← OSMnx graph downloader/cache
│       │   ├── graph_cache.py                    ← cache management
│       │   └── osm_downloader.py                 ← raw OSM download
│       ├── routing/
│       │   ├── fluid_routing.py                  ← FluidRouter class (NEEDS IMPROVEMENTS)
│       │   ├── penalty_model.py                  ← Temporal Penalty Pt (NEEDS IMPROVEMENTS)
│       │   └── shortest_path.py                  ← Dijkstra/A*/Bidirectional (UNDERUSED)
│       └── topology/
│           ├── tunnel_locking.py                 ← TunnelLocking class (EXISTS BUT NOT WIRED)
│           └── topology_validator.py             ← validation logic
├── lib/                                          ← Flutter frontend
│   └── services/
│       ├── routing_service.dart                  ← calls /route/plan
│       ├── map_service.dart                      ← calls /map/geocode, /map/autocomplete
│       ├── assistant_service.dart                ← calls /assistant/plan
│       └── backend_api_service.dart              ← Dio HTTP client
└── osm-data/
    └── graph_cache/                              ← .graphml files saved here
```

### 2.2 Current State of Every Broken File

#### `backend/api-server/app/services/geocoding_service.py` — BROKEN
- `geocode()`: Uses OSM Nominatim → poor results for Indian cities
- `autocomplete()`: Uses Nominatim → wrong suggestions
- `reverse_geocode()`: Uses Nominatim → works but unreliable
- `search_nearby()`: **COMPLETELY FAKE** — returns hardcoded `lat + 0.002` offsets with names like "Atm 1", "Atm 2". This causes wrong waypoints in every multi-stop route.
- `_query_nominatim()`: Rate-limited, India-biased poorly

#### `backend/api-server/app/services/routing_service.py` — BROKEN
- `compute_leg()`: Uses `radius_m=5000` hardcoded (wrong for variable distances)
- **NEVER passes `hour_of_day`** to FluidRouter — temporal penalties use `datetime.now().hour` internally by accident but are NOT controllable
- When OSMnx graph fails → falls to `_compute_mock_leg()` which draws a **STRAIGHT LINE** (Haversine, not roads)
- `_generate_instructions()`: Returns hardcoded `['Start navigation', 'Continue on route', 'Arrive at destination']` for EVERY route

#### `backend/api-server/app/services/mobile_route_planning_service.py` — BROKEN
- `_traffic_ratio()`: Returns `[1.05, 1.24, 1.38]` by option INDEX — hardcoded. Traffic level is determined by which option number it is, not any real data.
- `_traffic_level()` and `_traffic_color()`: Based on the fake ratio above
- `_optimize_stops()`: Uses straight-line distance (Haversine), not actual road distance

#### `backend/routing-engine/routing/fluid_routing.py` — WORKS BUT SUBOPTIMAL
- Uses `graph.copy()` on EVERY request — expensive memory operation for large graphs
- Uses standard Dijkstra via `nx.shortest_path()` — slower than A*
- `hour_of_day` parameter exists but is never passed from the API layer
- No route caching

#### `backend/routing-engine/routing/penalty_model.py` — WORKS BUT LIMITED
- `temporal_penalty_factor()`: Only uses time-of-day (historical assumption) — no real traffic
- Penalty profiles are hardcoded and never calibrated against real traffic
- `Pt` formula is time-only — does not factor in road surface condition

#### `backend/routing-engine/topology/tunnel_locking.py` — EXISTS BUT NOT WIRED
- The entire `TunnelLocking` class is fully implemented
- It is NEVER called from `routing_service.py` or anywhere in the request pipeline
- `compute_leg()` does not call it at all

#### `backend/api-server/app/config.py` — INCOMPLETE
- No `GOOGLE_MAPS_API_KEY` field
- No `BACKGROUND_TRAFFIC_REFRESH_SECONDS` field

#### `.env` — INCOMPLETE
```
BACKEND_BASE_URL=http://127.0.0.1:5000
MAPTILER_KEY=nJAHMj8cUAxKWL4uxGYq
TRAFFIC_REFRESH_SECONDS=45
```
Missing: `GOOGLE_MAPS_API_KEY`

---

## 3. ARCHITECTURE DECISIONS (DO NOT DEVIATE FROM THESE)

### 3.1 Routing Priority Chain (Option A — Non-Negotiable)
```
PRIMARY:  OSMnx graph → FluidRouter (multi-factor Pt) → TunnelLocking → polyline
FALLBACK: Google Directions API (real roads, not straight line)
LAST RESORT: Haversine straight line (only if both above fail)
```
Never skip the OSMnx primary. Never use Google Directions as primary routing.

### 3.2 Traffic Data Architecture (Critical Decision)
**DO NOT call Google Directions API per user route request for traffic data.**

Instead: A background thread runs every 30 minutes and makes 3 Google Directions calls for known reference routes in the city. These calls have `departure_time=now`. The ratio `duration_in_traffic / duration` gives a city-wide traffic multiplier. This multiplier is stored in memory. All FluidRouter calls read from memory — zero Google API cost per request.

Reference routes for Jalgaon:
1. Jalgaon Junction → D-Mart (North-South corridor)
2. Bus Stand → GCE Jalgaon (East-West corridor)  
3. Railway Station → Jalgaon City Center (Central corridor)

### 3.3 Multi-Factor Pt Formula (The Core Academic Innovation)
```
T_fluid = T_base × Pt

T_base = edge_length_m / (maxspeed_kmh × 1000/3600)   [always from OSM]

Pt = Road_Type_Factor(hour) × Traffic_Calibration × Condition_Factor

Road_Type_Factor(hour):
  → From existing temporal_profiles in penalty_model.py
  → morning_peak (7-10): primary=2.4, secondary=1.9, residential=1.1
  → evening_peak (17-20): primary=2.5, secondary=1.95, residential=1.12
  → off_peak: all = 1.0

Traffic_Calibration:
  → city_traffic_ratio from background thread (30-min cache)
  → Corrects Road_Type_Factor up or down based on real congestion
  → Formula: calibration = 0.5 + (0.5 × city_traffic_ratio)
  → If ratio=1.0 (free flow): calibration=1.0 (no change to time profile)
  → If ratio=2.0 (heavy): calibration=1.5 (amplifies all road penalties by 1.5x)
  → If ratio=0.8 (holiday, very light): calibration=0.9 (reduces all penalties)

Condition_Factor:
  → From OSM edge tags already in the NetworkX graph (NO API call needed)
  → surface=asphalt → 1.0
  → surface=concrete → 1.05
  → surface=paved (generic) → 1.05
  → surface=unpaved → 1.4
  → surface=gravel → 1.35
  → surface=dirt → 1.7
  → surface=mud → 2.0
  → smoothness=excellent → multiply by 0.95
  → smoothness=good → multiply by 1.0
  → smoothness=intermediate → multiply by 1.1
  → smoothness=bad → multiply by 1.25
  → smoothness=very_bad → multiply by 1.5
  → If no surface tag: default 1.1 (assume slightly suboptimal, common in India)
  → If both surface and smoothness present: apply both multipliers
  → lanes > 2 AND highway=primary → multiply by 0.9 (wide road, better flow)

IMPORTANT: Traffic and Time are NOT double-counted.
  → Road_Type_Factor gives the shape (which road types suffer in rush hour)
  → Traffic_Calibration scales the overall severity (how bad is today vs average)
  → These are multiplicative but independent — no correlation double-count
```

### 3.4 Gemini Intent Parsing Rule
Gemini must distinguish between named places and place categories:
- "Jalgaon Railway Station" → named place → use `geocode()`
- "ATM" / "hospital" / "cafe" / "pharmacy" / "petrol pump" → category → use `search_nearby()`

The system prompt to Gemini MUST include this distinction explicitly. Add a `PLACE_CATEGORIES` set as a Python backup guard — if Gemini misses it, the keyword list catches it.

```python
PLACE_CATEGORIES = {
    "atm", "hospital", "pharmacy", "cafe", "coffee", "restaurant",
    "petrol", "fuel", "gas station", "hotel", "police", "parking",
    "supermarket", "grocery", "mall", "clinic", "doctor", "bank",
    "school", "college", "bus stop", "metro", "temple", "mosque",
    "church", "park", "stadium", "cinema", "theatre", "library"
}
```

### 3.5 Graph Pre-Warming (Non-Negotiable for Demo)
The OSMnx graph for Jalgaon MUST be pre-loaded into memory when Flask starts.
First download takes 8-20 seconds from OSM servers. This CANNOT happen during a user request.
Pre-warm in Flask `create_app()` or in a startup hook. Keep the loaded graph as a module-level singleton.

### 3.6 Performance Requirements
- Best case (graph in memory, APIs fast): 0.7–1.2 seconds total
- Acceptable (graph on disk, load needed): 1.5–3.0 seconds
- Hard limit: 4 seconds. If exceeded, return partial result and log warning.
- Geocoding and Nearby Search MUST run in parallel (use `concurrent.futures.ThreadPoolExecutor`)

---

## 4. GOOGLE API SPECIFICATIONS

### 4.1 API Key Setup
Add to `.env`:
```
GOOGLE_MAPS_API_KEY=<user_fills_this_in>
```
Add to `config.py` (inside class `Config`):
```python
GOOGLE_MAPS_API_KEY = os.getenv('GOOGLE_MAPS_API_KEY', '')
BACKGROUND_TRAFFIC_REFRESH_SECONDS = int(os.getenv('TRAFFIC_REFRESH_SECONDS', 1800))
```

### 4.2 Google Geocoding API
```
GET https://maps.googleapis.com/maps/api/geocode/json
Params:
  address: <place name string>
  key: <GOOGLE_MAPS_API_KEY>
  region: in        ← biases results toward India
  language: en

Success condition: response.json()['status'] == 'OK'
Extract:
  lat = response['results'][0]['geometry']['location']['lat']
  lng = response['results'][0]['geometry']['location']['lng']
  formatted_address = response['results'][0]['formatted_address']
  place_id = response['results'][0]['place_id']

Timeout: 8 seconds
On failure: fall through to Nominatim
```

### 4.3 Google Places Autocomplete API
```
GET https://maps.googleapis.com/maps/api/place/autocomplete/json
Params:
  input: <query string>
  key: <GOOGLE_MAPS_API_KEY>
  components: country:in
  language: en
  types: geocode|establishment

Returns: predictions[] each with place_id and description
For each prediction → call Place Details to get coordinates
CACHE place_id → coordinates in a dict (never call Details twice for same place_id)
```

### 4.4 Google Place Details API (coordinates from place_id)
```
GET https://maps.googleapis.com/maps/api/place/details/json
Params:
  place_id: <from autocomplete>
  fields: geometry,name,formatted_address
  key: <GOOGLE_MAPS_API_KEY>
  language: en

Extract:
  lat = result['geometry']['location']['lat']
  lng = result['geometry']['location']['lng']
```

### 4.5 Google Places Nearby Search API (New — v1)
```
POST https://places.googleapis.com/v1/places:searchNearby
Headers:
  X-Goog-Api-Key: <GOOGLE_MAPS_API_KEY>
  X-Goog-FieldMask: places.displayName,places.location,places.formattedAddress,places.rating
  Content-Type: application/json

Body:
{
  "includedTypes": [<mapped google type>],
  "maxResultCount": 10,
  "locationRestriction": {
    "circle": {
      "center": {"latitude": <lat>, "longitude": <lon>},
      "radius": <radius_m as float>
    }
  }
}

Extract from each place:
  name = place['displayName']['text']
  lat = place['location']['latitude']
  lon = place['location']['longitude']
  address = place.get('formattedAddress', '')
  rating = place.get('rating', None)
  distance = haversine(center_lat, center_lon, lat, lon)

Sort results by distance ascending.
```

### 4.6 Place Type Mapping (generic → Google includedTypes)
```python
PLACE_TYPE_GOOGLE_MAP = {
    "atm": ["atm"],
    "hospital": ["hospital", "doctor"],
    "pharmacy": ["pharmacy", "drugstore"],
    "cafe": ["cafe"],
    "coffee": ["cafe"],
    "restaurant": ["restaurant"],
    "food": ["restaurant"],
    "petrol": ["gas_station"],
    "fuel": ["gas_station"],
    "gas station": ["gas_station"],
    "hotel": ["hotel", "lodging"],
    "police": ["police"],
    "parking": ["parking"],
    "supermarket": ["supermarket", "grocery_store"],
    "grocery": ["supermarket"],
    "mall": ["shopping_mall"],
    "bank": ["bank"],
    "school": ["school"],
    "college": ["university"],
    "bus stop": ["bus_stop", "transit_station"],
    "railway": ["train_station", "transit_station"],
    "temple": ["hindu_temple"],
    "mosque": ["mosque"],
    "church": ["church"],
    "park": ["park"],
    "stadium": ["stadium"],
    "cinema": ["movie_theater"],
    "library": ["library"],
    "clinic": ["doctor", "hospital"],
}
# Default: [place_type] (pass through as-is)
```

### 4.7 Google Directions API (Fallback + Background Calibration)
```
GET https://maps.googleapis.com/maps/api/directions/json
Params:
  origin: <lat>,<lon>
  destination: <lat>,<lon>
  mode: driving
  departure_time: now         ← ONLY for background calibration calls
  traffic_model: best_guess   ← ONLY for background calibration calls
  key: <GOOGLE_MAPS_API_KEY>

For routing fallback (no departure_time needed):
  Extract:
    legs[0].distance.value → distance_m
    legs[0].duration.value → duration_s
    overview_polyline.points → encoded polyline string
    legs[0].steps[].html_instructions → strip HTML tags → instruction text

For background calibration:
  Extract:
    legs[0].duration.value → free_flow_seconds
    legs[0].duration_in_traffic.value → actual_seconds
    ratio = actual_seconds / free_flow_seconds
    Store this ratio in memory

Decode Google encoded polyline:
  Use the `polyline` Python package: polyline.decode(encoded_string)
  Returns list of (lat, lng) tuples
  Convert to [[lat, lng], ...] for consistency with rest of app
```

### 4.8 Google Reverse Geocoding
```
GET https://maps.googleapis.com/maps/api/geocode/json
Params:
  latlng: <lat>,<lon>
  key: <GOOGLE_MAPS_API_KEY>
  language: en

Extract: results[0].formatted_address
```

---

## 5. BACKGROUND TRAFFIC CALIBRATION SYSTEM

This is a Python `threading.Thread` that runs as a daemon alongside Flask.

### 5.1 In-Memory Traffic State (module-level singleton)
```python
# In a new file: backend/api-server/app/services/traffic_state.py
import threading
from datetime import datetime

_lock = threading.Lock()
_state = {
    "city_traffic_ratio": 1.0,       # 1.0 = free flow, 2.0 = heavy
    "last_updated": None,             # datetime
    "label": "unknown",              # "free", "light", "moderate", "heavy"
    "reference_ratios": [],           # individual ratios from each reference route
}

def get_traffic_state() -> dict:
    with _lock:
        return dict(_state)

def update_traffic_state(ratios: list[float]) -> None:
    with _lock:
        avg = sum(ratios) / len(ratios) if ratios else 1.0
        _state["city_traffic_ratio"] = round(avg, 3)
        _state["last_updated"] = datetime.utcnow().isoformat() + "Z"
        _state["reference_ratios"] = ratios
        if avg < 1.1:
            _state["label"] = "free"
        elif avg < 1.3:
            _state["label"] = "light"
        elif avg < 1.6:
            _state["label"] = "moderate"
        elif avg < 2.0:
            _state["label"] = "heavy"
        else:
            _state["label"] = "severe"
```

### 5.2 Reference Routes for Jalgaon
```python
JALGAON_REFERENCE_ROUTES = [
    {
        "name": "Junction to DMart",
        "origin": "21.0047,75.5619",
        "destination": "21.0077,75.5626",
    },
    {
        "name": "Bus Stand to GCE",
        "origin": "21.0095,75.5580",
        "destination": "21.0191,75.5648",
    },
    {
        "name": "Station to City Center",
        "origin": "21.0047,75.5619",
        "destination": "21.0100,75.5700",
    },
]
```

### 5.3 Background Thread Logic
```python
# In a new file: backend/api-server/app/services/traffic_poller.py
import threading, time, requests, os
from app.services.traffic_state import update_traffic_state
from app.utils.logger import get_logger

logger = get_logger(__name__)
REFRESH_SECONDS = int(os.getenv("TRAFFIC_REFRESH_SECONDS", 1800))  # 30 min default

def _poll_once(api_key: str) -> None:
    from app.services.traffic_calibration import JALGAON_REFERENCE_ROUTES
    ratios = []
    for route in JALGAON_REFERENCE_ROUTES:
        try:
            r = requests.get(
                "https://maps.googleapis.com/maps/api/directions/json",
                params={
                    "origin": route["origin"],
                    "destination": route["destination"],
                    "mode": "driving",
                    "departure_time": "now",
                    "traffic_model": "best_guess",
                    "key": api_key,
                },
                timeout=10,
            )
            data = r.json()
            if data.get("status") == "OK":
                leg = data["routes"][0]["legs"][0]
                free_flow = leg["duration"]["value"]
                in_traffic = leg.get("duration_in_traffic", {}).get("value", free_flow)
                ratio = in_traffic / max(free_flow, 1)
                ratios.append(ratio)
                logger.debug(f"Traffic ratio for {route['name']}: {ratio:.2f}")
        except Exception as e:
            logger.warning(f"Traffic poll failed for {route['name']}: {e}")
    if ratios:
        update_traffic_state(ratios)
        logger.info(f"Traffic state updated: avg ratio = {sum(ratios)/len(ratios):.2f}")

def start_traffic_poller(api_key: str) -> None:
    if not api_key:
        logger.warning("No GOOGLE_MAPS_API_KEY — traffic calibration disabled")
        return
    def loop():
        _poll_once(api_key)  # run immediately at startup
        while True:
            time.sleep(REFRESH_SECONDS)
            _poll_once(api_key)
    t = threading.Thread(target=loop, daemon=True, name="TrafficPoller")
    t.start()
    logger.info(f"Traffic poller started (refresh every {REFRESH_SECONDS}s)")
```

### 5.4 Start the Poller in Flask App Factory
In `backend/api-server/app/main.py`, inside `create_app()`, after all blueprints registered:
```python
from app.services.traffic_poller import start_traffic_poller
import os
start_traffic_poller(os.getenv("GOOGLE_MAPS_API_KEY", ""))
```

Also trigger graph pre-warm here:
```python
from app.services.graph_warmup import warm_graph_for_city
warm_graph_for_city("Jalgaon, Maharashtra, India")
```

---

## 6. GRAPH PRE-WARMING

Create a new file: `backend/api-server/app/services/graph_warmup.py`

```python
# This runs at Flask startup. Downloads/loads the OSMnx graph for the city.
# Stores it in a module-level dict so routing_service can access it instantly.
import threading
from app.utils.logger import get_logger

logger = get_logger(__name__)
_warm_graphs: dict = {}  # city_key → nx.MultiDiGraph
_warm_lock = threading.Lock()

def warm_graph_for_city(city_name: str) -> None:
    def _load():
        try:
            from routing.graph_loader import GraphLoader  # routing-engine import
            loader = GraphLoader()
            graph = loader.load_for_city(city_name, network_type="drive")
            with _warm_lock:
                key = city_name.lower().replace(" ", "_").replace(",", "")
                _warm_graphs[key] = graph
            logger.info(f"Graph pre-warmed: {city_name} ({graph.number_of_nodes()} nodes)")
        except Exception as e:
            logger.error(f"Graph pre-warm failed for {city_name}: {e}")
    t = threading.Thread(target=_load, daemon=True, name=f"GraphWarm-{city_name}")
    t.start()

def get_warm_graph(city_name: str):
    key = city_name.lower().replace(" ", "_").replace(",", "")
    with _warm_lock:
        return _warm_graphs.get(key)
```

`routing_service.compute_leg()` must check the warm graph first before calling `load_for_area()`.

---

## END OF PART 1
## Continue reading MASTER_INSTRUCTION_PART2.md before writing any code.
