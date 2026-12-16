# Database Schema Design (Multi-Role Marketplace)

Portable **SQLAlchemy 2.0** ORM models ([backend/app/db/models.py](../backend/app/db/models.py)) and SQL reference ([backend/app/db/schema.sql](../backend/app/db/schema.sql)) running zero-config on **SQLite** and ready for **PostgreSQL** via `DATABASE_URL`.

## Entity-Relationship Diagram

```mermaid
erDiagram
    LOCALITIES ||--o{ USERS : "near"
    LOCALITIES ||--o{ JOBS : "site"
    LOCALITIES ||--o{ PROJECTS : "site"
    LOCALITIES ||--o{ DEMAND_HISTORY : "region"
    USERS ||--o{ ACCOUNTS : "owns_role_accounts"
    ACCOUNTS ||--o{ USER_DOCUMENTS : "verifies"
    ACCOUNTS ||--o| WORKER_PROFILES : "worker"
    ACCOUNTS ||--o| EMPLOYER_PROFILES : "employer"
    ACCOUNTS ||--o| CLIENT_PROFILES : "client"
    ACCOUNTS ||--o| PROFESSIONAL_PROFILES : "professional"
    ACCOUNTS ||--o{ MATCHING_PREFERENCES : "personalizes"
    ACCOUNTS ||--o{ NOTIFICATIONS : "receives"
    ACCOUNTS ||--o{ AUDIT_LOGS : "audited"
    WORKER_PROFILES ||--o{ WORKER_SKILLS : "has"
    SKILLS ||--o{ WORKER_SKILLS : "tagged"
    EMPLOYER_PROFILES ||--o{ JOBS : "posts"
    JOBS ||--o{ JOB_SKILLS : "requires"
    SKILLS ||--o{ JOB_SKILLS : "required_in"
    CLIENT_PROFILES ||--o{ PROJECTS : "creates"
    PROFESSIONAL_PROFILES ||--o{ PORTFOLIO_ITEMS : "showcases"
    JOBS ||--o{ ENGAGEMENTS : "job_requests"
    PROJECTS ||--o{ ENGAGEMENTS : "project_requests"
    ENGAGEMENTS ||--o{ REVIEWS : "reviewed_in"
```

## Table Groups

1. **Identity & Security:** `users`, `accounts` (role-isolated credentials), `user_documents`, `audit_logs`, `reports`.
2. **Role Profiles:** `worker_profiles`, `worker_skills`, `employer_profiles`, `client_profiles`, `professional_profiles`, `portfolio_items`.
3. **Marketplace:** `jobs`, `job_skills`, `projects`, `engagements` (dual `job` / `project` tracking with `contact_shared` consent), `reviews`, `notifications`.
4. **Intelligence & Personalization:** `matching_preferences`, `recommendation_logs`, `user_interactions`, `demand_history`.
