# Frontend — Local Job & Skill Matching Portal

Mobile-first React + Vite UI built for low-friction daily-wage job discovery, employer hiring, explainable skill matching, and baseline evaluation.

## Run Locally

1. Start the FastAPI backend (`backend/.venv/Scripts/uvicorn.exe app.main:app --reload`).
2. Start the frontend (`npm run dev` inside `frontend/`).
3. Open `http://localhost:5173`. Vite proxies `/api` requests to `http://127.0.0.1:8000`.
