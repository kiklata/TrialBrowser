# TrialBrowser

A clinical trial intelligence platform powered by [ClinicalTrials.gov](https://clinicaltrials.gov) data. Browse, filter, and analyze 600,000+ trials by drug, target, sponsor, and indication.

<p align="center">
  <img src="docs/screenshot_readouts.png" alt="TrialBrowser — PDCD1 Readouts dashboard" width="880">
</p>

![Stack](https://img.shields.io/badge/stack-FastAPI%20%7C%20PostgreSQL%20%7C%20React-blue)
![Data](https://img.shields.io/badge/data-ClinicalTrials.gov%20API%20v2-green)

## Screenshots

<details>
<summary><b>Click to view all screenshots</b> (Landscape · Readouts · Drugs · Trials · Sponsors · CGT)</summary>
<br>

**Targets — Landscape** (drug × phase heatmap)
<p><img src="docs/screenshot_targets.png" alt="Targets landscape" width="880"></p>

**Targets — Readouts** (4-chart dashboard)
<p><img src="docs/screenshot_readouts.png" alt="Targets readouts" width="880"></p>

**Drugs**
<p><img src="docs/screenshot_drugs.png" alt="Drugs tab" width="880"></p>

**Trials**
<p><img src="docs/screenshot_trials.png" alt="Trials tab" width="880"></p>

**Sponsors**
<p><img src="docs/screenshot_sponsors.png" alt="Sponsors tab" width="880"></p>

**CGT — Cell & Gene Therapy**
<p><img src="docs/screenshot_cgt.png" alt="CGT tab" width="880"></p>

</details>

## Features

- **Targets** — Browse 1,800+ therapeutic targets grouped by protein family; click any target to see all drugs in development, phase breakdown, primary completion timeline, top sponsors, and trial sites by country
  - **Landscape view**: drug × phase heatmap + completion timeline + sponsors/regions side by side
  - **Readouts view**: 4 charts in a horizontal grid — completion timeline, trial status donut, top indications, and trial sites by country; plus top sponsors bar
- **Drugs** — 8,600+ canonical drugs matched to ChEMBL; per-drug view shows phase heatmap, top sponsors, and paginated trial list
- **Trials** — Full-text search across 600k+ trials; filter by phase, status, drug, sponsor; sortable columns
- **Sponsors** — Top-100 sponsor landing page; company detail view with phase distribution chart, top drugs, target coverage, and all trials
- **CGT** — Cell & gene therapy browser: 4,600+ trials classified by modality (Cell Therapy by cell type → technique, Gene Therapy by editing mechanism, RNA Therapy, Oncolytic Virus); detail view with target antigens, indications, completion timeline, regions, sponsors, and trial status donut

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
| `drugs` | Canonical drug list (matched via ChEMBL 37) |
| `drug_synonyms` | Brand names, INN variants, research codes |
| `targets` | Canonical targets with family grouping |
| `drug_targets` | N:N drug ↔ target relationships (source: chembl/opentargets/keyword) |
| `trial_drugs` | N:N trial ↔ canonical drug links |
| `trial_countries` | Trial site countries (backfilled from CT.gov API) |
| `mv_targets` | Materialized view — target list with aggregated stats (~26 ms) |
| `mv_drugs` | Materialized view — drug list with aggregated stats |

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
| GET | `/api/targets` | List all canonical targets (from materialized view, ~26 ms) |
| GET | `/api/drugs` | List canonical drugs with trial counts |
| GET | `/api/landscape?target=GLP1R` | Drug × phase heatmap data |
| GET | `/api/trials?drug=semaglutide&phase=PHASE3` | Paginated trial list (sortable) |
| GET | `/api/sponsors?target=GLP1R` | Top sponsors by trial count |
| GET | `/api/sponsors/top?limit=100` | Global top sponsors — landing page |
| GET | `/api/sponsors/detail?name=Novo+Nordisk` | Full sponsor dashboard |
| GET | `/api/sponsors/search?name=Pfizer` | Search sponsors by name |
| GET | `/api/readouts?target=GLP1R` | Primary completion timeline by phase |
| GET | `/api/regions?target=GLP1R` | Trial sites by country |
| GET | `/api/status?target=GLP1R` | Trial status breakdown (recruiting/completed/…) |
| GET | `/api/conditions?target=GLP1R` | Top indications for a target |
| GET | `/api/cgt/stats` | CGT modality breakdown (category + cell type) |
| GET | `/api/cgt/targets?modality=CAR-T` | Target antigens within a CGT modality |
| GET | `/api/cgt/trials?modality=CAR-T&target=CD19` | Paginated CGT trial list |
| GET | `/api/cgt/conditions?modality=CAR-T` | Top indications for a CGT modality |
| GET | `/api/cgt/sponsors?modality=CAR-T` | Top sponsors for a CGT modality |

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
