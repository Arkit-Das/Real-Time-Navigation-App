# Unified Project Setup Guide

Complete setup instructions for the final unified navigation prototype (Flutter mobile app + Python backend).

## Prerequisites

- **Python 3.9+** (tested with 3.10+)
- **Windows/Mac/Linux** with PowerShell/Bash
- **Git** (for cloning)
- **~2GB free disk space** (for dependencies + OSM data cache)

### Windows-Specific Prerequisites
- Visual C++ Build Tools or Microsoft Visual Studio (for packages like `geopandas`, `shapely`)
- PowerShell 5.1+ (comes with Windows 10+)

### macOS-Specific Prerequisites
```bash
# Install dependencies via Homebrew if not present
brew install python@3.11
```

### Linux-Specific Prerequisites
```bash
# Ubuntu/Debian
sudo apt-get install python3.11 python3.11-venv build-essential python3.11-dev

# Fedora/RHEL
sudo dnf install python3.11 python3.11-devel gcc gcc-c++
```

---

## Setup Steps

### 1. Navigate to Project Root

```powershell
# PowerShell (Windows)
cd D:\FInal
```

```bash
# Bash (macOS/Linux)
cd /path/to/FInal
```

### 2. Create Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
```

**macOS/Linux (Bash):**
```bash
python3.11 -m venv .venv
# or if python3.11 is not in PATH:
/usr/local/opt/python@3.11/bin/python3.11 -m venv .venv
```

### 3. Activate Virtual Environment

**Windows (PowerShell):**
```powershell
& .\.venv\Scripts\Activate.ps1
```

If you get an execution policy error:
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

**macOS/Linux (Bash):**
```bash
source .venv/bin/activate
```

You should see `(.venv)` prefix in your terminal prompt after activation.

### 4. Upgrade pip and Install Core Tools

```bash
# Works on all platforms once venv is activated
python -m pip install --upgrade pip setuptools wheel
```

### 5. Install Project Dependencies

```bash
pip install -r requirements.txt
```

**Installation Time:** ~5-15 minutes depending on internet speed (geopandas/scipy are large)

### 6. Verify Installation

```bash
python -c "import osmnx, networkx, flask, pydantic; print('✓ All core dependencies installed')"
```

### 7. (Optional) Create .env File

For development, create a `.env` file in the project root:

```bash
# .env
FLASK_ENV=development
FLASK_DEBUG=1
GOOGLE_API_KEY=your-gemini-api-key-here
REDIS_URL=redis://localhost:6379/0
DATABASE_URL=postgresql://rtnai_user:rtnai_password@localhost:5432/rtnai_db
```

### 8. (Optional) Set Up Database & Redis

Using Docker Compose:
```bash
docker-compose up -d postgres redis
```

Or install locally:
- **PostgreSQL**: https://www.postgresql.org/download/
- **Redis**: https://redis.io/download

---

## Running the Application

### Start API Server

```bash
# From project root with .venv activated
cd backend/api-server
python -m app.main
# or
gunicorn --bind 0.0.0.0:5000 app:app
```

Server runs at `http://localhost:5000`

### Run On Physical Android Device (USB Debugging)

1. Enable Developer options and USB debugging on phone.
2. Connect phone by USB and trust the computer when prompted.
3. Verify device connection:

```bash
adb devices
flutter devices
```

4. Start backend from laptop:

```bash
cd backend/api-server
python -m app.main
```

5. For USB-only routing to backend, create reverse port tunnel:

```bash
adb reverse tcp:5000 tcp:5000
```

6. Set app backend in root `.env`:

```text
BACKEND_BASE_URL=http://127.0.0.1:5000
```

7. Run app on phone:

```bash
flutter run -d <device_id>
```

Alternative (same Wi-Fi network): set `BACKEND_BASE_URL` to `http://<laptop-lan-ip>:5000` and allow firewall inbound port 5000.

### Run Tests

```bash
# From project root with .venv activated
pytest
# or specific test file
pytest tests/test_api_routes.py -v
```

### Run Scripts

```bash
# Download OSM data for a city
python scripts/download_osm_data.py "Jalgaon, Maharashtra, India"

# Build graph from OSM data
python scripts/build_graph.py ./osm-data/jalgaon_drive_20240403.graphml ./osm-data/graphs/
```

---

## Project Structure

```
FInal/
├── backend/                          # All backend services
│   ├── ai-engine/                   # AI intent parsing (Gemini/LangGraph)
│   ├── api-server/                  # Flask REST API
│   └── routing-engine/              # Geospatial routing engine
├── database/                        # SQL schemas and seed data
├── scripts/                         # Utility scripts (OSM download, graph building)
├── tests/                           # Pytest test suite
├── requirements.txt                 # All dependencies (consolidated)
└── docker-compose.yml               # Container orchestration
```

---

## Environment Variables Reference

| Variable | Default | Required | Description |
|----------|---------|----------|-------------|
| `FLASK_ENV` | development | No | Flask environment (development/production/testing) |
| `FLASK_DEBUG` | 0 | No | Enable Flask debug mode |
| `GOOGLE_API_KEY` | - | Yes* | Google Gemini API key (*for AI features) |
| `REDIS_URL` | redis://localhost:6379/0 | No | Redis connection string |
| `DATABASE_URL` | postgresql://... | No | PostgreSQL connection string |
| `LOG_LEVEL` | INFO | No | Logging level (DEBUG/INFO/WARNING/ERROR) |

---

## Troubleshooting

### Issue: `geopandas` installation fails on Windows

**Solution:**
```powershell
pip install --upgrade pyproj
pip install geopandas
```

Or use pre-built wheels from: https://www.lfd.uci.edu/~gohlke/pythonlibs/

### Issue: `ModuleNotFoundError: No module named 'routing_engine'`

**Solution:** Ensure you're running from the project root and venv is activated:
```bash
cd d:\FInal
& .\.venv\Scripts\Activate.ps1  # Windows
```

### Issue: PostgreSQL/Redis connection errors

**Solution:** Check services are running:
```bash
# Docker
docker ps

# Local (macOS)
brew services list
```

### Issue: Activation script doesn't work on macOS/Linux

**Solution:** Check file permissions:
```bash
chmod +x .venv/bin/activate
source .venv/bin/activate
```

---

## Deactivating Virtual Environment

When finished, deactivate the virtual environment:

```bash
deactivate
```

---

## Next Steps

1. **Set up database**: `python database/seed_data.sql`
2. **Get Gemini API key**: https://ai.google.dev/
3. **Download OSM data**: `python scripts/download_osm_data.py "Your City"`
4. **Run tests**: `pytest -v`
5. **Start server**: See "Running the Application" above
