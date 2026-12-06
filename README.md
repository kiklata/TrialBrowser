# TrialBrowser

A clinical trial intelligence platform powered by [ClinicalTrials.gov](https://clinicaltrials.gov) data. Browse, filter, and analyze 600,000+ trials by drug, target, sponsor, and indication.

![TrialBrowser screenshot](docs/screenshot.png)

![Stack](https://img.shields.io/badge/stack-FastAPI%20%7C%20PostgreSQL%20%7C%20React-blue)
![Data](https://img.shields.io/badge/data-ClinicalTrials.gov%20API%20v2-green)

## Features

- **Targets** — Browse therapeutic targets (e.g. GLP1R); see all drugs in development, their phases, and top sponsors
- **Drugs** — Per-drug view: phase breakdown, primary completion timeline, top sponsors
- **Trials** — Full-text search across 600k+ trials; filter by phase, status, sponsor
- **Sponsors** — Company-level dashboard: trial count, phase distribution, top drugs, target coverage

## Architecture

```
ClinicalTrials.gov API v2
        │
        ▼
backend/pipeline/      ← Python fetch + load scripts
        │
        ▼
PostgreSQL 16          ← relational schema (trials, drugs, targets, trial_drugs …)
        │
        ▼
backend/api/           ← FastAPI (port 8751)
        │
        ▼
frontend-app/          ← React + TypeScript + Vite (port 5174)
```

## Database Schema

| Table | Description |
|-------|-------------|
| `trials` | 600k+ studies from ClinicalTrials.gov |
| `interventions` | Drugs/devices per trial |
| `conditions` | Indications per trial |
| `drugs` | Canonical drug list (from ChEMBL) |
| `targets` | Canonical targets (e.g. GLP1R = CHEMBL1784) |
| `drug_targets` | N:N drug ↔ target relationships |
| `trial_drugs` | N:N trial ↔ canonical drug links |
| `drug_synonyms` | Brand names, INN variants |

## Quick Start

### Prerequisites

- Docker
- Python 3.11+ with pip
- Node.js 18+

### 1. Start PostgreSQL

```bash
docker run -d \
  --name trialbrowser-pg \
  -e POSTGRES_DB=trialbrowser \
  -e POSTGRES_USER=trial \
  -e POSTGRES_PASSWORD=trial123 \
  -v ~/trialbrowser-pgdata:/var/lib/postgresql/data \
  -p 5432:5432 \
  postgres:16
```

### 2. Install backend dependencies

```bash
cd backend
pip install fastapi "uvicorn[standard]" sqlalchemy "psycopg[binary]" httpx python-dotenv
```

Create `backend/.env`:
```
DATABASE_URL=postgresql+psycopg://trial:trial123@localhost:5432/trialbrowser
```

### 3. Download trial data

Download all 600k+ studies (~35 min):
```bash
cd backend
python -m pipeline.full_download
```

Or fetch a specific topic only:
```bash
python -m pipeline.run --query GLP1R
```

### 4. Start the API

```bash
cd backend
uvicorn api.main:app --host 0.0.0.0 --port 8751
```

API docs: http://localhost:8751/docs

### 5. Start the frontend

```bash
cd frontend-app
npm install
npm run dev -- --port 5174
```

App: http://localhost:5174

### One-click start (after first setup)

```bash
./start.sh        # start all services
./start.sh stop   # stop all services
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/targets` | List all canonical targets |
| GET | `/api/drugs` | List canonical drugs with trial counts |
| GET | `/api/landscape?target=GLP1R` | Drug × phase heatmap data |
| GET | `/api/trials?drug=semaglutide&phase=PHASE3` | Paginated trial list |
| GET | `/api/sponsors?target=GLP1R` | Top sponsors by trial count |
| GET | `/api/sponsors/detail?name=Novo+Nordisk` | Full sponsor dashboard |
| GET | `/api/readouts?target=GLP1R` | Primary completion timeline |

## Data Sources

- **Trial data**: [ClinicalTrials.gov API v2](https://clinicaltrials.gov/data-api/api) — updated daily, public domain
- **Drug–target relationships**: [ChEMBL REST API](https://www.ebi.ac.uk/chembl/api/data/) — EBI, CC BY-SA 3.0

## Project Structure

```
TrialBrowser/
├── backend/
│   ├── api/
│   │   ├── main.py
│   │   └── routes/           # landscape, trials, sponsors, targets, readouts
│   ├── db/
│   │   └── models.py         # SQLAlchemy ORM models
│   └── pipeline/
│       ├── fetch.py          # ClinicalTrials.gov API client
│       ├── load.py           # incremental upsert loader
│       ├── full_download.py  # full bulk download (600k studies)
│       └── run.py            # CLI entry point
├── frontend-app/
│   └── src/
│       ├── App.tsx
│       ├── api.ts
│       ├── components/       # LandscapeTable, SponsorChart, ReadoutChart, TrialsList
│       └── pages/            # TargetsPage, DrugsPage, DrugDetailPage, SponsorsDetailPage
├── docker-compose.yml
└── start.sh
```
