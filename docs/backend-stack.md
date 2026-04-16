# RTNAi - Real Time Navigation AI

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Flutter 3.x](https://img.shields.io/badge/flutter-3.x-blue.svg)](https://flutter.dev/)

> An intelligent, lightweight navigation system using Thin Client / Smart Server architecture with AI-powered mission understanding.

---

## Project Overview

RTNAi (Real Time Navigation AI) is a final year engineering project that combines modern geospatial routing with AI-powered natural language understanding. Users can express navigation goals in natural language like *"Find a coffee shop then go to the railway station"* and the system will parse this into structured waypoints and compute optimal routes.

### Key Features

- **Natural Language Mission Input**: Describe your navigation goals in plain English
- **AI-Powered Waypoint Extraction**: Google Gemini + LangGraph for intelligent parsing
- **Real-Time Routing**: OSMnx + NetworkX for efficient path computation
- **Fluid Routing**: Dynamic penalty-based routing considering traffic conditions
- **Lightweight Mobile Client**: Flutter app with minimal processing overhead
- **Smart Server Architecture**: All heavy computation happens server-side

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        FLUTTER MOBILE APP                        │
│    (Map Rendering, GPS Tracking, Route Display, User Input)     │
└─────────────────────────────┬───────────────────────────────────┘
                              │ HTTP/WebSocket
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      FLASK API SERVER                            │
│         (Route Requests, Intent Parsing, Session Mgmt)          │
└──────────┬──────────────────────────────────┬───────────────────┘
           │                                  │
           ▼                                  ▼
┌─────────────────────┐            ┌─────────────────────────────┐
│   ROUTING ENGINE    │            │    AI MISSION ENGINE        │
│  (OSMnx, NetworkX)  │            │  (Gemini, LangGraph)        │
│  - Graph Loading    │            │  - Intent Parsing           │
│  - Shortest Path    │            │  - Waypoint Extraction      │
│  - Fluid Routing    │            │  - Tool Routing             │
└─────────┬───────────┘            └─────────────────────────────┘
          │
          ▼
┌─────────────────────┐
│  PostgreSQL/PostGIS │
│  - Route History    │
│  - Traffic Data     │
│  - User Sessions    │
└─────────────────────┘
```

---

## Tech Stack

### Mobile Client
- **Flutter 3.x** - Cross-platform mobile framework
- **Google Maps Flutter** - Map rendering
- **Dio** - HTTP client
- **Provider/Riverpod** - State management

### Backend
- **Python 3.10+** - Primary language
- **Flask** - Web framework with Blueprints
- **OSMnx** - OpenStreetMap network analysis
- **NetworkX** - Graph algorithms
- **PostgreSQL + PostGIS** - Spatial database
- **Redis** - Caching layer (optional)

### AI Engine
- **Google Gemini API** - Large Language Model
- **LangGraph** - Agent workflow orchestration
- **LangChain** - LLM tooling

### DevOps
- **Docker & Docker Compose** - Containerization
- **pytest** - Testing framework

---

## Installation

### Prerequisites

- Python 3.10+
- Flutter SDK 3.x
- Docker & Docker Compose
- PostgreSQL 14+ with PostGIS
- Google Gemini API Key

### Clone Repository

```bash
git clone https://github.com/your-org/rtna-navigation-system.git
cd rtna-navigation-system
```

### Backend Setup

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
.\venv\Scripts\activate  # Windows

# Install dependencies
pip install -r backend/api-server/requirements.txt
pip install -r backend/routing-engine/requirements.txt
pip install -r backend/ai-engine/requirements.txt

# Set environment variables
cp .env.example .env
# Edit .env with your API keys and database credentials

# Initialize database
docker-compose up -d postgres
psql -U postgres -d rtnai -f database/schema.sql
```

### Flutter Setup

```bash
flutter pub get
```

---

## Running the Backend

### Using Docker Compose (Recommended)

```bash
docker-compose up --build
```

### Manual Start

```bash
# Terminal 1: Start Flask API
cd backend/api-server
python -m app.main

# Terminal 2: Ensure PostgreSQL is running
docker-compose up postgres
```

The API will be available at `http://localhost:5000`

### API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/route` | Compute route between waypoints |
| POST | `/api/intent` | Parse natural language mission |
| GET | `/api/health` | Health check endpoint |

---

## Running the Flutter App

```bash
# Run on connected device/emulator
flutter run

# Build APK
flutter build apk --release
```

---

## Project Structure

```
project-root/
├── backend/
│   ├── api-server/      # Flask REST API
│   ├── routing-engine/  # OSMnx/NetworkX routing
│   ├── ai-engine/       # Gemini/LangGraph AI
│   └── legacy-fastapi/  # Previous backend kept for reference
├── lib/                 # Flutter application source
├── android/             # Flutter Android platform files
├── ios/                 # Flutter iOS platform files
├── web/                 # Flutter web platform files
├── database/            # SQL schemas
├── osm-data/            # Cached road graphs
├── scripts/            # Utility scripts
├── tests/              # Test suites
└── docs/               # Documentation
```

---

## Future Scope

- [ ] **Real-time Traffic Integration**: Live traffic data from external APIs
- [ ] **Voice Navigation**: Turn-by-turn voice guidance
- [ ] **Multi-modal Routing**: Support for walking, cycling, public transit
- [ ] **Offline Mode**: Cached maps and routes for offline use
- [ ] **Route Sharing**: Share routes with other users
- [ ] **ETA Predictions**: ML-based arrival time estimation
- [ ] **Hazard Reporting**: Community-sourced road hazard alerts
- [ ] **AR Navigation**: Augmented reality turn indicators

---

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit changes (`git commit -m 'Add AmazingFeature'`)
4. Push to branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

---

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

## Authors

- **RTNAi Team** - Final Year Engineering Project

---

## Acknowledgments

- OpenStreetMap contributors for map data
- Google for Gemini API
- The OSMnx and NetworkX communities
