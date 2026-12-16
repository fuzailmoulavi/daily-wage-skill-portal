# Frontend — Local Worker Multi-Role PWA

React 19 + TypeScript + Vite frontend featuring role-specific dashboards (`Worker`, `Employer`, `Client`, `Professional`), personalized matching sliders, dual evaluation (`Match Lab`), demand forecasting (`Forecast`), and offline-aware PWA support (`manifest.webmanifest`, `sw.js`, local drafts, and offline queue).

## Commands
- `npm.cmd run dev -- --host --port 5173` — Start dev server proxying `/api` to FastAPI (`127.0.0.1:8000`)
- `npm.cmd run typecheck` — Strict TypeScript verification (`tsc --noEmit`)
- `npm.cmd run build` — Typecheck + code-split Vite production bundle
