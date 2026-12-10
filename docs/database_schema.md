# Database Schema Design

The database layer uses **SQLAlchemy 2.0** with portable column types so it runs zero-config on **SQLite** for the MVP and can migrate directly to **PostgreSQL** by updating `DATABASE_URL`.

## Entity-Relationship Diagram

```mermaid
erDiagram
    LOCALITIES ||--o{ USERS : "resides_near"
    LOCALITIES ||--o{ JOBS : "located_near"
    USERS ||--o| WORKER_PROFILES : "has_worker_profile"
    USERS ||--o| EMPLOYER_PROFILES : "has_employer_profile"
    USERS ||--o{ NOTIFICATIONS : "receives"
    USERS ||--o{ REPORTS : "submits"
    SKILLS ||--o{ WORKER_SKILLS : "possessed_by"
    WORKER_PROFILES ||--o{ WORKER_SKILLS : "lists"
    EMPLOYER_PROFILES ||--o{ JOBS : "posts"
    JOBS ||--o{ JOB_SKILLS : "requires"
    SKILLS ||--o{ JOB_SKILLS : "required_in"
    JOBS ||--o{ ENGAGEMENTS : "has_applications_invites"
    WORKER_PROFILES ||--o{ ENGAGEMENTS : "participates_in"

    LOCALITIES {
        int id PK
        string name UK
        string zone
        float latitude
        float longitude
    }
    SKILLS {
        int id PK
        string slug UK
        string name
        string sector
        string icon_key
        int typical_wage_min
        int typical_wage_max
    }
    USERS {
        int id PK
        string name
        string role
        string phone
        int locality_id FK
        string preferred_language
        bool is_verified
    }
    WORKER_PROFILES {
        int id PK
        int user_id FK
        float experience_years
        int expected_daily_wage
        bool wage_negotiable
        float travel_radius_km
        string availability_status
        string shift_preference
        json available_weekdays
        int completed_jobs_count
        float avg_rating
    }
    EMPLOYER_PROFILES {
        int id PK
        int user_id FK
        string employer_type
        string organization_name
        float avg_rating
        int total_jobs_posted
    }
    JOBS {
        int id PK
        int employer_id FK
        string title
        string sector
        int daily_wage
        bool wage_negotiable
        date work_date
        int duration_days
        string shift
        float hours_per_day
        int workers_needed
        int locality_id FK
        string status
    }
    ENGAGEMENTS {
        int id PK
        int job_id FK
        int worker_id FK
        string initiated_by
        string status
        int proposed_wage
        float match_score
        json match_explanation
        bool contact_shared
        int worker_rating
        int employer_rating
    }
```

## Key Privacy & Integrity Rules

1. **Approximate Location Only (`localities`):** Workers and jobs link to `localities` (city junctions / wards) rather than exact street coordinates.
2. **Consent-Gated Contact (`engagements.contact_shared`):** API serializers withhold `users.phone` from public listings and only reveal contact details once an engagement is `accepted` (or `completed`) and `contact_shared` is true.
3. **One Engagement Per Worker-Job Pair:** `UNIQUE (job_id, worker_id)` prevents duplicate applications or invitations for the same job.
4. **Status Lifecycle:** `pending -> accepted / declined / withdrawn -> completed`.
5. **SQLite to PostgreSQL Portability:** Uses standard SQL types (`INTEGER`, `VARCHAR`, `FLOAT`, `BOOLEAN`, `DATE`, `DATETIME`, `JSON`), avoiding SQLite-only or Postgres-only types during MVP while keeping a clean path to PostGIS later.
