# RailPlan Studio — Train Scheduling & Timetable Management System

A full-stack railway timetable planning, validation, and analysis platform designed for railway engineering study and planning exercises (relevant to technology workflows in **CRIS**, **RailTel**, and **RDSO**).

> **NON-OPERATIONAL PLANNING DISCLAIMER**
> All schedules, station records, sections, and validation findings in this platform are **planning checks only**, generated strictly from user-entered planning assumptions and clearly labelled synthetic study data. This software **must never** be used to generate or transmit real railway movement authorities, interlocking commands, or certified operating plans.

---

## Key Features

- **Network & Rolling Stock Study Master**: Manage synthetic/study stations (platform counts, corridor km, default minimum halts), track sections (single / double / multiple line, distance, max planning speed, minimum runtime, headway), and study trains.
- **Train-Wise & Station-Wise Timetables**: Create and edit multi-stop schedules with `HH:MM` arrival/departure times, `+Nd` day offsets across midnight, platform numbers, minimum halt durations, technical halts, cumulative distance, and 7-day running masks (`Mon–Sun`).
- **Time Arithmetic Across Midnight & Weekdays**: Cyclic 7-day (`10,080` minute) interval expansion detects overlaps across midnight and across Sunday night → Monday morning boundaries.
- **Automated Planning Checks & Conflict Warnings**:
  - Impossible-time detection (departure before arrival, zero/negative section running time, decreasing cumulative distance).
  - Minimum-halt verification against stop and station defaults.
  - Section minimum runtime and maximum planning speed checks.
  - Platform number validity and cyclic platform-occupancy overlap checks (with configurable clearance buffer).
  - Single-line opposing/following section occupancy overlaps and double/multiple-line directional headway / mid-section overtaking warnings.
- **Interactive Time-Distance (Stringline) Planning Graph**: SVG space-time visualization plotting train trajectories across corridor kilometers and overnight hours.
- **Calendar & Running-Day Views**: Weekly `Mon–Sun` matrix plus projected multi-day date grids.
- **Timetable Versioning, Review Workflow & Diff Compare**: Clone versions into new drafts, transition through `draft → in_review → published → archived` with role enforcement (`admin`, `planner`, `reviewer`), compare any two versions stop-by-stop with minute shift deltas, and inspect audit change history.
- **Bulk Import, Exports & Printable Reports**: Dry-run validated CSV/JSON bulk import with downloadable sample templates, CSV export, server-generated PDF study reports (`fpdf2`), and print-optimized UI layouts.

---

## Architecture

```text
├── backend/
│   ├── alembic/                 # Alembic database migrations (86c36353d446_initial_schema.py)
│   ├── app/
│   │   ├── api/                 # FastAPI routers (auth, network, timetables, deps)
│   │   ├── core/                # Settings, SQLAlchemy engine/session, bcrypt + JWT security
│   │   ├── models/              # Normalized ORM models (User, Station, Section, Train, etc.)
│   │   ├── schemas/             # Pydantic v2 validation schemas
│   │   └── services/            # time_math, validation, compare, export_import, audit, seed
│   ├── sample_data/             # Sample CSV & JSON bulk-import templates
│   └── tests/                   # Pytest unit & API integration tests
├── frontend/
│   ├── src/
│   │   ├── components/          # StringlineChart, ScheduleEditorModal, StationBoard, Calendar, etc.
│   │   ├── utils/               # Client-side time arithmetic & schedule validation + Vitest tests
│   │   ├── api.ts               # Typed REST client
│   │   └── App.tsx              # Responsive workspace UI with RBAC & print styling
├── docker-compose.yml           # PostgreSQL + FastAPI + Nginx-served React frontend
└── .env.example                 # Environment variable template
```

---

## Database Schema

- **`users`**: `id`, `email`, `full_name`, `role` (`admin` | `planner` | `reviewer`), `hashed_password`, `is_active`, `created_at`
- **`stations`**: `id`, `code`, `name`, `zone_label`, `km_from_origin`, `platform_count`, `default_min_halt_minutes`, `notes`, `provenance`, `created_at`
- **`sections`**: `id`, `code`, `name`, `from_station_id`, `to_station_id`, `distance_km`, `track_type` (`single` | `double` | `multiple`), `max_planning_speed_kmph`, `min_running_minutes`, `headway_minutes`, `provenance`
- **`trains`**: `id`, `train_number`, `name`, `service_type`, `running_days_mask` (7-char `0/1` Mon–Sun), `default_rake_type`, `provenance`
- **`timetable_versions`**: `id`, `version_code`, `title`, `description`, `status` (`draft` | `in_review` | `published` | `archived`), `base_version_id`, `effective_from`, `effective_to`, `planning_disclaimer`, `created_by_id`, `reviewed_by_id`, `review_notes`
- **`train_schedules`**: `id`, `version_id`, `train_id`, `running_days_mask`, `is_active`, `notes` (unique per `version_id, train_id`)
- **`schedule_stops`**: `id`, `train_schedule_id`, `stop_sequence`, `station_id`, `section_id`, `arrival_time`, `arrival_day_offset`, `departure_time`, `departure_day_offset`, `platform_number`, `min_halt_minutes`, `is_technical_halt`, `distance_km`, `remarks`
- **`audit_logs`**: `id`, `actor_id`, `actor_email`, `action`, `entity_type`, `entity_id`, `version_id`, `summary`, `diff_json`, `created_at`

---

## API Endpoints (`/api/v1`)

| Group | Endpoints |
| :--- | :--- |
| **Auth & Users** | `POST /auth/login`, `GET /auth/me`, `GET /users`, `POST /users`, `PATCH /users/{id}` |
| **Network Master** | `GET/POST /stations`, `PATCH/DELETE /stations/{id}`, `GET/POST /sections`, `PATCH/DELETE /sections/{id}`, `GET/POST /trains`, `PATCH/DELETE /trains/{id}` |
| **Versions & Workflow** | `GET/POST /versions`, `GET/PATCH/DELETE /versions/{id}`, `POST /versions/{id}/status`, `GET /versions/compare?base_id=&target_id=` |
| **Schedules & Views** | `GET/PUT /versions/{id}/schedules`, `DELETE /versions/{id}/schedules/{schedule_id}`, `GET /versions/{id}/station-board/{station_id}`, `GET /versions/{id}/calendar` |
| **Analysis & I/O** | `GET /versions/{id}/validate`, `GET /versions/{id}/export/csv`, `GET /versions/{id}/export/pdf`, `POST /versions/{id}/import`, `GET /sample-templates/{csv\|json}`, `GET /audit-logs` |
| **Health** | `GET /health` |

Interactive OpenAPI docs are available at `http://127.0.0.1:8000/docs` when the backend is running.

---

## Local Setup & Run Commands (Windows PowerShell)

### 1. Backend (FastAPI + SQLite local dev)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Frontend (React + Vite + Tailwind)
Open a second PowerShell terminal:
```powershell
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173** in your browser.

### Demo Login Accounts (Seeded Synthetic Data)
| Role | Email | Password | Capabilities |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin@railplan.demo` | `Admin@123` | Full system, user management, master data, publish/archive |
| **Planner** | `planner@railplan.demo` | `Planner@123` | Create/clone drafts, edit schedules, bulk import, submit for review |
| **Reviewer** | `reviewer@railplan.demo` | `Reviewer@123` | Read all data, run planning checks, compare versions, approve/return review |

---

## Docker Compose Deployment (PostgreSQL + FastAPI + Nginx)

Copy `.env.example` to `.env` and update `SECRET_KEY` before deploying:
```powershell
Copy-Item .env.example .env
docker compose up --build -d
```
- Frontend UI: `http://localhost:8080`
- Backend API & Swagger: `http://localhost:8000/docs`

---

## Vercel Deployment (Multi-Service Frontend + FastAPI)

This repository uses [Vercel Services](https://vercel.com/docs/services) (`vercel.json` + `.vercelignore`) to deploy both services in a single Vercel project:

- **`frontend`** (`frontend/`, Vite React SPA) — serves `/` and static assets
- **`backend`** (`backend/`, FastAPI `app/main.py`) — handles `/api/*`, `/health`, `/docs`, `/redoc`, and `/openapi.json`

1. Import the GitHub repository in **Vercel** with the default Root Directory (`.`).
2. Test both services together locally with `vercel dev`.
3. **Recommended Environment Variables in Vercel Project Settings**:
   - `SECRET_KEY`: a long random secret for JWT signing
   - `DATABASE_URL`: a managed PostgreSQL connection string (e.g. Neon, Supabase, or Vercel Postgres — `postgres://` and `postgresql://` URLs are automatically normalized to `postgresql+psycopg://`)
   - *(Optional demo mode)*: If `DATABASE_URL` is omitted, the backend automatically falls back to ephemeral `/tmp/railplan.db` SQLite with synthetic demo data seeded per serverless instance.

---

## Environment Variables (`.env.example`)

| Variable | Default | Description |
| :--- | :--- | :--- |
| `SECRET_KEY` | `change-me-in-production...` | JWT HS256 signing key |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `480` | Access token lifetime |
| `DATABASE_URL` | `sqlite:///./railplan.db` | SQLAlchemy DB URL (use `postgresql+psycopg://...` in PostgreSQL) |
| `BACKEND_CORS_ORIGINS` | `http://localhost:5173,...` | Comma-separated allowed origins |
| `DEFAULT_PLATFORM_BUFFER_MINUTES` | `5` | Default platform clearance window for planning checks |
| `SEED_DEMO_DATA` | `true` | Seed synthetic study corridor & demo users when empty |

---

## Testing, Linting & Build

**Backend (`backend/`):**
```powershell
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\ruff.exe check app tests
```

**Frontend (`frontend/`):**
```powershell
npm run lint
npm test
npm run build
```

---

## Limitations & Data Provenance

- All preloaded stations (`SIM-A` to `SIM-E`), sections (`SEC-AB` to `SEC-DE`), and trains (`90101`–`90310`) are **synthetic study data** explicitly tagged `SYNTHETIC_DEMO_DATA`. No official Indian Railways operational datasets, CRIS/NTES feeds, or live platform numbers are used or claimed.
- Section and platform conflict checks rely solely on user-entered timetable assumptions (average section runtime, static headway, and simple dwell buffers) rather than signalling block-section physics, gradient braking curves, or station interlocking route tables.
- External rail data integration (when licensed) should be implemented as an adapter feeding `stations`, `sections`, and `trains` with explicit `provenance` metadata.

---

## Screenshots to Capture (Portfolio Checklist)

1. Sign-in screen with Planning Study disclaimer and RBAC role selector
2. Overview Dashboard with Time-Distance (Stringline) Planning Graph
3. Train-Wise Timetable & Overnight Schedule Editor (`+1d` midnight crossing)
4. Planning Checks & Conflict Warnings (Single-line section & platform overlap)
5. Version Comparison Diff & Audit Change History
6. Bulk CSV/JSON Dry-Run Import & Generated PDF Study Report

## Future Improvements

- Interactive drag-to-adjust trajectories on the Stringline chart
- Rake-link turnaround & crew-link study constraints
- Multi-corridor route graphing with Leaflet/OpenStreetMap when licensed geo-coordinates are supplied
- Automated conflict-resolution slot suggestions (study heuristics)
