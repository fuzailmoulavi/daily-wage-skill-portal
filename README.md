# Local Job & Skill Matching Portal for Daily-Wage Workers

> **College Mini-Project (CSE / AI&ML)** — Anjuman Institute of Technology and Management, Bhatkal, Karnataka  
> **Team:** Maviz Ruknuddin (`2AB25CI054`), Mohammed Fuzail (`2AB25CI062`), Maaiz Kattingeri (`2AB25CI049`), Raif Quazi (`2AB25CI064`), Suhaim Abdul Samad (`2AB25CI086`)  
> **Guide:** Mr. Chinmay, Lecturer

A local-first, mobile-friendly web portal (**Local Worker**) connecting daily-wage workers and local employers (contractors, households, farms, businesses) through structured skills, approximate locality matching, availability, wage compatibility, and explainable recommendations.

---

## Completed Build Milestones

- [x] **Step 1 — Scaffolding, Schema, Skill Taxonomy & Seed Data**
  - Portable SQLite / PostgreSQL-ready schema ([docs/database_schema.md](docs/database_schema.md), `backend/app/db/models.py`, `backend/app/db/schema.sql`)
  - Shared skill taxonomy (13 skills across Construction, Home Services, Agriculture & Logistics) and 12 Bhatkal-area localities
  - Idempotent seed & evaluation dataset (`12` workers, `4` employers, `7` jobs, `3` engagements, `5` evaluation cases)
- [x] **Step 2 — FastAPI Backend & 3-Stage Explainable Matching Engine**
  - Eligibility filter (mandatory skills, Haversine distance `<= travel_radius_km`, availability status, weekday match, and accepted-booking date conflict check)
  - Weighted ranking: `Match Score = 0.35S + 0.25L + 0.20A + 0.10E + 0.10W`
  - Human-readable factor explanations + baseline evaluator (`100%` Top-1 vs. `60%` distance-only baseline across the 5 test scenarios)
  - Full `pending -> accepted / declined / withdrawn -> completed` engagement lifecycle with consent-gated phone unlocking and ratings
- [x] **Step 3 — Mobile-First React + Vite UI**
  - Icon-driven mobile-first UI with sticky mobile bottom nav and desktop tabs
  - Instant Worker / Employer Demo Switcher + New Profile Registration
  - Worker Job Discovery, Profile/Availability Editor, Employer Candidate Ranking + Exclusions, Post Job, Notifications, Safety Reporting, and `Match Lab` Evaluation Dashboard
- [x] **Step 4 — Automated Tests, Live Verification & Startup Script**
  - Backend unit + FastAPI integration tests (`backend/tests/`, `pytest`)
  - Production frontend bundle (`vite build`) and one-command local startup script (`start_dev.ps1`)

---

## Tech Stack

| Layer | Technology | Notes |
| --- | --- | --- |
| **Frontend** | React 19 + Vite + Lucide Icons | Mobile-first CSS, icon-driven cards, proxies `/api` to FastAPI |
| **Backend API** | Python 3.12 + FastAPI + Uvicorn | Pydantic v2 validation, OpenAPI docs at `/docs` |
| **Data Layer** | SQLAlchemy 2.0 on SQLite (MVP) | Switch `DATABASE_URL` in `backend/.env` for PostgreSQL |
| **Matching Module** | Pure Python rule-based engine | Transparent eligibility checks + weighted scoring + baseline comparison |

---

## Quick Start

### Option A: One-Command Launch (Windows PowerShell)
```powershell
.\start_dev.ps1
```
Then open `http://localhost:5173` (and FastAPI interactive docs at `http://127.0.0.1:8000/docs`).

### Option B: Manual Start (Two Terminals)
1. **Backend API (`http://127.0.0.1:8000`)**
   ```powershell
   cd backend
   .\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
   ```
2. **Frontend UI (`http://localhost:5173`)**
   ```powershell
   cd frontend
   npm.cmd run dev -- --host --port 5173
   ```

---

## Running Tests & Evaluation

- **Backend Automated Tests (`pytest`):**
  ```powershell
  cd backend
  .\.venv\Scripts\python.exe -m pytest -v
  ```
- **Frontend Production Build:**
  ```powershell
  cd frontend
  npm.cmd run build
  ```
- **Live Matching Evaluation:** Open the **Match Lab** tab in the UI or call `GET http://127.0.0.1:8000/api/v1/evaluation/compare`.

---

## Project Structure

```text
mini project/
├── README.md
├── start_dev.ps1
├── docs/
│   ├── architecture.md
│   └── database_schema.md
├── backend/
│   ├── .env.example
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py
│   │   ├── core/config.py
│   │   ├── data/
│   │   │   ├── taxonomy.json
│   │   │   ├── localities.json
│   │   │   └── seed_data.json
│   │   ├── db/
│   │   │   ├── base.py
│   │   │   ├── models.py
│   │   │   ├── schema.sql
│   │   │   └── seed.py
│   │   ├── schemas/portal.py
│   │   ├── services/matching.py
│   │   └── api/
│   │       ├── serializers.py
│   │       └── routes/
│   │           ├── reference.py
│   │           ├── profiles.py
│   │           ├── jobs.py
│   │           ├── engagements.py
│   │           ├── notifications.py
│   │           ├── reports.py
│   │           └── evaluation.py
│   └── tests/
│       ├── conftest.py
│       ├── test_matching_engine.py
│       └── test_api_flow.py
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── App.jsx
        ├── styles.css
        ├── api/client.js
        └── components/
```
