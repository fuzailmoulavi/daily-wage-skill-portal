# System Architecture & Dual Matching Specification

## 1. Multi-Role Marketplace Scope (4 Roles)

A single modular platform connects four distinct role experiences while keeping credentials and permissions strictly isolated per account:

| Role | Primary Capabilities |
| --- | --- |
| **Worker** | Discover ranked daily jobs, apply (with offline queue support), manage availability/skills, submit verification docs, review employers |
| **Employer** | Post daily jobs (auto-saved drafts), customize ranking weights, inspect ranked eligible workers, invite/hire, review workers |
| **Client / Project Owner** | Create multi-week projects with mandatory degrees/licenses, customize client weights, compare ranked professionals, hire & track teams |
| **Professional** | Manage qualifications, licenses, verification docs, & portfolio items; discover matching projects; submit proposals & deliver |

---

## 2. Security, RBAC & Privacy Controls

1. **Isolated Role Accounts (`accounts` -> `users`):** A person wanting multiple roles registers separate role-specific accounts (`role` in `'worker' | 'employer' | 'client' | 'professional'`).
2. **Server-Side JWT & Ownership Enforcement:** Every protected write, recommendation, engagement, notification, and preference endpoint validates a signed HS256 JWT, checks the role permission matrix, and verifies record ownership.
3. **Privacy by Default:** Approximate locality centroids protect home addresses; phone numbers stay masked until an engagement is `accepted`.
4. **Rate Limits & Audit Logs:** Sliding-window rate limiting on auth and write routes, paired with persistent `audit_logs`.

---

## 3. Dual Explainable Matching Engines

### Engine 1: Daily-Wage Matching (`Worker <-> Job`)
- **Independent Hard Filters:** Mandatory skill(s), availability status (`available`), weekday alignment, accepted-booking schedule conflict check, distance `<= travel_radius_km`, and optional user hard filters (`max_distance_km`, `max_daily_wage`, `min_experience_years`, `verified_only`).
- **Default Weighted Formula:**

$$P_{\text{daily}} = 0.35 S + 0.20 D + 0.20 W + 0.15 E + 0.10 A$$

### Engine 2: Professional Project Matching (`Professional <-> Project`)
- **Independent Hard Filters:** Mandatory qualifications (`B.Arch`, `M.Tech Structural`, etc.), mandatory licenses (`COA Registered`, `Licensed Structural Engineer`, etc.), specialization overlap, travel radius, and budget ceiling. High scores never compensate for missing mandatory credentials.
- **Default Weighted Formula:**

$$P_{\text{project}} = 0.25 Q + 0.25 Sp + 0.20 E + 0.15 Pf + 0.05 L + 0.05 F + 0.05 A$$

### Personalization Design Rules
- Stored per `(account_id, context)` in `matching_preferences`.
- Weights must be non-negative and sum to `1.0` (`100%`), with instant reset to defaults.

---

## 4. Intelligence, Forecasting & PWA Performance

- **Cold-Start -> ML Readiness:** `recommendation_logs` and `user_interactions` (`view`, `click`, `apply`, `invite`, `accept`, `complete`) collect reliable signals while keeping transparent rule-based ranking active until interaction thresholds are met.
- **Separate Demand Forecasting Series:** Moving Average (4-week) + Holt Exponential Smoothing compute 4-week forecasts with 80% uncertainty bands and holdout backtest MAE, keeping **Daily-Wage** and **Professional-Project** series strictly separate.
- **Low-End Phone Strategy:** React `lazy()` code splitting keeps initial compressed JS at `~90 KB` (`< 150 KB` target), paired with `manifest.webmanifest`, service worker caching (`sw.js`), skeleton loaders, debounced search, auto-saved drafts, and an offline submission queue.
