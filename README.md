# Local Worker — Multi-Role Skill-Matching Portal

> **College Mini-Project (CSE / AI&ML)** — Anjuman Institute of Technology and Management, Bhatkal, Karnataka  
> **Team:** Maviz Ruknuddin (`2AB25CI054`), Mohammed Fuzail (`2AB25CI062`), Maaiz Kattingeri (`2AB25CI049`), Raif Quazi (`2AB25CI064`), Suhaim Abdul Samad (`2AB25CI086`)  
> **Guide:** Mr. Chinmay, Lecturer

A local-first, mobile-friendly web portal & offline-aware PWA (**Local Worker**) connecting **Daily-Wage Workers**, **Employers**, **Clients / Project Owners**, and **Professionals** (Architects, Civil/Structural Engineers, Contractors) through explainable dual-engine matching, personalized weights, JWT role isolation, and demand forecasting.

---

## Key Capabilities

- **4 Role-Specific Experiences & JWT RBAC**
  - Separate role-specific registration/login (`worker`, `employer`, `client`, `professional`) with signed HS256 JWT tokens, server-side role & ownership checks, verification documents, sliding-window rate limits, and audit logs.
  - 1-click Demo Login (`PIN: 1234`) across all 4 roles for effortless testing and college presentations.
- **Dual Explainable Matching Engines**
  - **Daily-Wage Engine (`0.35S + 0.20D + 0.20W + 0.15E + 0.10A`):** Independent hard eligibility checks (skills, radius, availability, weekday, accepted-booking date conflicts) + weighted ranking + plain-English reasons.
  - **Professional Project Engine (`0.25Q + 0.25Sp + 0.20E + 0.15Pf + 0.05L + 0.05F + 0.05A`):** Enforces mandatory qualifications & licenses before ranking by credentials, specialization, experience, portfolio, location, fee, and availability.
- **Personalized Matching Mode**
  - Per-account, per-context weight sliders (validated to `100%`) plus independent hard constraints (`max_distance_km`, `max_daily_wage` / `max_budget`, `verified_only`) and instant reset to defaults.
- **Intelligence, Evaluation & Demand Forecasting**
  - Interaction signal logging (`recommendation_logs`, `user_interactions`) and cold-start ML readiness tracking.
  - **Match Lab:** Compares weighted engines vs. distance-only baselines using Top-1 Accuracy, `Precision@3`, `NDCG@3`, and hard-exclusion accuracy across `8` scenarios (`5` daily-wage + `3` professional).
  - **Demand Forecast:** Separate Daily-Wage & Professional-Project forecasting using 4-week Moving Average + Holt Exponential Smoothing with 80% uncertainty intervals and holdout MAE.
- **Low-End Phone Performance & Offline-Aware PWA**
  - React + TypeScript + Vite with `React.lazy()` code splitting (`89.99 KB` initial gzipped JS `< 150 KB` target), `manifest.webmanifest`, service worker (`sw.js`), skeleton loaders, debounced search, auto-saved job/project drafts, and offline submission queue (`Pending Sync`).

---

## Tech Stack

| Layer | Technology |
| --- | --- |
| **Frontend** | React 19 + TypeScript + Vite + Lucide Icons + PWA (`sw.js`) |
| **Backend API** | Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy 2.0 |
| **Security** | PBKDF2-SHA256 passwords + HS256 JWT + RBAC & ownership guards + Audit Logs |
| **Data Layer** | SQLite (`mini_portal.db` MVP) — PostgreSQL-ready via `DATABASE_URL` |
| **Matching & Forecasting** | Pure Python dual-engine ranking + Moving Average & Holt Exponential Smoothing |

---

## Quick Start

### One-Command Launch (Windows PowerShell)
```powershell
.\start_dev.ps1
```
Open `http://localhost:5173/` (API docs: `http://127.0.0.1:8000/docs`).

### Manual Start (Two Terminals)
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

## Tests & Verification

- **Backend Unit & RBAC Integration Suite (`11` tests):**
  ```powershell
  cd backend
  .\.venv\Scripts\python.exe -m pytest -v
  ```
- **Frontend TypeScript Check & Production Build:**
  ```powershell
  cd frontend
  npm.cmd run build
  ```
