# 5G Network Planning With AI

![Python](https://img.shields.io/badge/Python-3.11-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.116.1-009688)
![React](https://img.shields.io/badge/React-18.3-61DAFB)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED)
![PostGIS](https://img.shields.io/badge/PostgreSQL-15%20%2B%20PostGIS-336791)

An end-to-end 5G/6G network planning platform for experimenting with radio coverage, gNodeB placement, AI-assisted optimization, and optional digital-twin validation.

The stack combines:

- a **React + Vite + Cesium** frontend for 3D geospatial planning,
- a **FastAPI backend** for auth, projects, simulations, datasets, and orchestration,
- a separate **AI engine** for RF simulation and optimization,
- **PostgreSQL + PostGIS**, **Redis**, and **MinIO** for persistence and async jobs,
- optional **Free5GC + UERANSIM** integration for network-like validation.

## Highlights

- Create planning projects from a geographic bounding box.
- Add and manage gNodeB candidates with radio parameters.
- Generate RF heatmaps for **RSRP**, **RSRQ**, and **SINR**.
- Compare baseline, optimized, and high-density deployment scenarios.
- Train optional hybrid ML residual models from measurement data.
- Run a digital twin loop with graceful fallback when external services are unavailable.

## Architecture

```mermaid
flowchart LR
   UI[Frontend\nReact + Vite + Cesium] --> API[Backend\nFastAPI]
   API --> WORKER[Celery Worker]
   API --> RF[AI Engine\nFastAPI]
   WORKER --> RF
   API --> PG[(PostgreSQL + PostGIS)]
   WORKER --> PG
   API --> RD[(Redis)]
   WORKER --> RD
   API --> MI[(MinIO)]
   RF --> MI
   API -. optional .-> F5[Free5GC]
   API -. optional .-> UE[UERANSIM]
```

## Repository layout

```text
backend/            FastAPI API, auth, database models, Celery tasks, orchestration
ai-engine/          RF simulation and optimization microservice
frontend/           React + TypeScript UI for maps, dashboards, and planning
digital-twin/       Calibration and orchestration helpers for twin workflows
infra/              Free5GC and UERANSIM configuration files
docs/               Additional project documentation
docker-compose.yml  Local multi-service runtime
```

## Quick start with Docker

### Prerequisites

- Docker Desktop or Docker Engine with Compose support
- Git

### Run the stack

```bash
docker compose up --build
```

Open the services below when the containers are ready:

- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000`
- AI engine: `http://localhost:8001`
- MinIO Console: `http://localhost:9001`
- MinIO API: `http://localhost:9000`

### Optional 5G core profile

```bash
docker compose --profile free5gc up --build
```

That starts the Free5GC and UERANSIM containers on the internal `5g-core-net` network.

## Environment variables

Example files are included in the repository:

- `backend/.env.example`
- `frontend/.env.example`

Useful values to configure:

- `DATABASE_URL`
- `REDIS_URL`
- `CELERY_BROKER_URL`
- `CELERY_RESULT_BACKEND`
- `MINIO_ENDPOINT`
- `AI_ENGINE_URL`
- `FREE5GC_MODE`
- `VITE_API_BASE_URL`
- `VITE_CESIUM_ION_TOKEN`

For local development, the backend example uses `localhost` services, while the Docker stack points services at the Compose network names.

## Local development

If you prefer to run services without Docker, install dependencies in each folder and start them separately.

### Backend

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### AI engine

```bash
cd ai-engine
pip install -r requirements.txt
uvicorn main:app --reload --port 8001
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

## Testing

- Backend tests: `backend/tests/`
- AI engine tests: `ai-engine/tests/`

Typical commands:

```bash
cd backend
pytest
```

```bash
cd ai-engine
pytest
```

## API overview

### Backend

The backend exposes routes under `/api/v1` for:

- authentication and user management,
- project and gNodeB planning,
- RF coverage simulation,
- scenario generation and comparison,
- coverage job orchestration,
- dataset ingestion,
- hybrid model training,
- live KPI streaming.

### AI engine

The AI engine provides RF-specific endpoints for:

- simulation,
- coverage computation,
- layout optimization,
- temporal simulation,
- environment configuration,
- hybrid model status and reload.

## Notes

- The platform prefers the AI engine for heavy RF work but includes fallbacks so the core app still works if it is unavailable.
- A default development user is seeded on startup: `test@test.com` / `test1234`.
- Hybrid ML training is optional; physics-based simulation works on its own.

## Documentation

Additional project docs live in:

- `PROJECT_DOCUMENTATION.md`
- `SYSTEM_ARCHITECTURE.md`
- `NETWORKING_TECHNICAL_REPORT.md`
- `docs/digital-twin-implementation.md`

## License

No license file is currently included. Add one before publishing publicly if needed.

