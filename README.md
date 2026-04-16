## Intelligent Navigation System

This project now includes:

- MapTiler map rendering with route overlays
- Multi-stop route planning with waypoint optimization
- Alternative route comparison with traffic-aware metrics
- Smart assistant planning (`/assistant/plan`) with local intent extraction
- Places discovery for pharmacy, fuel, and restaurant stop insertion

## Setup

1. Create `.env` in project root (copy from `.env.example`):
   - `BACKEND_BASE_URL=http://10.0.2.2:5000` (Android emulator default)
   - `MAPTILER_KEY=<your_maptiler_key>`
2. Install Flask backend dependencies:

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt
```

3. Start backend API:

```bash
cd backend/api-server
../../.venv/Scripts/python -m app.main
```

4. Start Flutter app:

```bash
flutter pub get
flutter run
```

## Final Project Structure

```text
FInal/
   backend/
      api-server/        # Active Flask backend consumed by Flutter app
      routing-engine/    # Graph routing and topology modules
      ai-engine/         # Intent parsing and mission understanding
   lib/                 # Flutter app source
   android/ ios/ web/   # Flutter platform targets
   scripts/             # Utility scripts for OSM and graph tasks
   tests/               # Python backend tests
   database/            # SQL schema and seed files
   osm-data/            # Graph cache and OSM artifacts
```

## Run As Working Prototype (Phone + Python Backend)

### 1. Start Python backend on your laptop

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt
cd backend/api-server
../../.venv/Scripts/python -m app.main
```

Backend should be reachable at:
- `http://127.0.0.1:5000` on laptop itself
- `http://<your-laptop-lan-ip>:5000` from phone on same Wi-Fi

### 2. Connect phone with USB debugging

1. On Android phone: Settings -> About phone -> tap Build number 7 times.
2. Open Developer options -> enable USB debugging.
3. Connect USB cable and allow debugging prompt.
4. Verify device:

```bash
adb devices
flutter devices
```

### 3. Choose backend connectivity mode for physical phone

#### Option A (recommended for USB): adb reverse tunnel

```bash
adb reverse tcp:5000 tcp:5000
```

Then set `.env`:

```text
BACKEND_BASE_URL=http://127.0.0.1:5000
```

#### Option B (Wi-Fi LAN)

1. Get laptop IP using `ipconfig` (example `192.168.1.34`).
2. Ensure phone and laptop are on same network.
3. Ensure Windows Firewall allows inbound TCP 5000.
4. Set `.env`:

```text
BACKEND_BASE_URL=http://192.168.1.34:5000
```

### 4. Run Flutter app on phone

```bash
flutter pub get
flutter run -d <your_device_id>
```

If app was already running, stop and run again after `.env` changes.

### 5. Quick demo checklist

1. Search place in map autocomplete.
2. Plan route using source/destination and optional stop.
3. Open assistant and send a route command.
4. Add, update, and delete a saved location.

If all four work, your prototype is fully operational for demo.

## Backend APIs

- `POST /map/geocode`
- `POST /map/reverse-geocode`
- `GET /map/autocomplete?query=...`
- `POST /route/plan`
- `POST /assistant/plan`
- `POST /assistant/chat`
- `GET/POST/PATCH/DELETE /saved`

## UI Modules

- `MapComponent`: map rendering, route polylines, traffic overlay
- `RoutePlanner`: source/destination/stops/autocomplete/optimize controls
- `AssistantChat`: natural-language planning assistant
