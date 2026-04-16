## Intelligent Navigation System

This project now includes:

- MapTiler map rendering with route overlays
- Multi-stop route planning with waypoint optimization
- Alternative route comparison with traffic-aware metrics
- Smart assistant planning (`/assistant/plan`) with local intent extraction
- Places discovery for pharmacy, fuel, and restaurant stop insertion

## Setup

1. Create `.env` in project root (copy from `.env.example`):
   - `BACKEND_BASE_URL=http://10.0.2.2:8000`
   - `MAPTILER_KEY=<your_maptiler_key>`
2. Create `backend/.env` (copy from `backend/.env.example`).
3. Install backend dependencies:

```bash
cd backend
python -m venv ../.venv
../.venv/Scripts/pip install -r requirements.txt
```

4. Start backend API:

```bash
cd backend
../.venv/Scripts/python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

5. Start Flutter app:

```bash
flutter pub get
flutter run
```

## Backend APIs

- `POST /map/geocode`
- `POST /map/reverse-geocode`
- `GET /map/autocomplete?query=...`
- `POST /route/plan`
- `POST /assistant/plan`

## UI Modules

- `MapComponent`: map rendering, route polylines, traffic overlay
- `RoutePlanner`: source/destination/stops/autocomplete/optimize controls
- `AssistantChat`: natural-language planning assistant
