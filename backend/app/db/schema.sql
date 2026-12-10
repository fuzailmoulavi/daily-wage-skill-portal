-- Portable SQL DDL reference for Local Job & Skill Matching Portal
-- Compatible with SQLite 3 (MVP) and PostgreSQL 15+ (with minor SERIAL/IDENTITY syntax adjustment if run raw).

CREATE TABLE IF NOT EXISTS localities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(120) NOT NULL UNIQUE,
    zone VARCHAR(80) NOT NULL,
    latitude FLOAT NOT NULL,
    longitude FLOAT NOT NULL
);

CREATE TABLE IF NOT EXISTS skills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug VARCHAR(64) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL,
    short_label VARCHAR(60) NOT NULL,
    sector VARCHAR(64) NOT NULL,
    icon_key VARCHAR(64) NOT NULL,
    description VARCHAR(255) NOT NULL,
    typical_wage_min INTEGER NOT NULL,
    typical_wage_max INTEGER NOT NULL,
    related_slugs JSON NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(120) NOT NULL,
    role VARCHAR(20) NOT NULL CHECK (role IN ('worker', 'employer')),
    phone VARCHAR(30) NOT NULL,
    locality_id INTEGER NOT NULL REFERENCES localities(id),
    preferred_language VARCHAR(16) NOT NULL DEFAULT 'en',
    is_verified BOOLEAN NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS worker_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    experience_years FLOAT NOT NULL DEFAULT 0.0,
    expected_daily_wage INTEGER NOT NULL,
    wage_negotiable BOOLEAN NOT NULL DEFAULT 1,
    travel_radius_km FLOAT NOT NULL DEFAULT 10.0,
    availability_status VARCHAR(24) NOT NULL DEFAULT 'available'
        CHECK (availability_status IN ('available', 'busy', 'on_leave')),
    shift_preference VARCHAR(24) NOT NULL DEFAULT 'full_day'
        CHECK (shift_preference IN ('morning', 'afternoon', 'full_day', 'flexible')),
    available_weekdays JSON NOT NULL,
    completed_jobs_count INTEGER NOT NULL DEFAULT 0,
    avg_rating FLOAT,
    bio_note VARCHAR(255)
);

CREATE TABLE IF NOT EXISTS worker_skills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    worker_id INTEGER NOT NULL REFERENCES worker_profiles(id) ON DELETE CASCADE,
    skill_id INTEGER NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    is_primary BOOLEAN NOT NULL DEFAULT 0,
    years_in_skill FLOAT NOT NULL DEFAULT 0.0,
    UNIQUE (worker_id, skill_id)
);

CREATE TABLE IF NOT EXISTS employer_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    employer_type VARCHAR(30) NOT NULL
        CHECK (employer_type IN ('household', 'contractor', 'business', 'farm')),
    organization_name VARCHAR(140),
    avg_rating FLOAT,
    total_jobs_posted INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    employer_id INTEGER NOT NULL REFERENCES employer_profiles(id) ON DELETE CASCADE,
    title VARCHAR(160) NOT NULL,
    sector VARCHAR(64) NOT NULL,
    description VARCHAR(500),
    daily_wage INTEGER NOT NULL,
    wage_negotiable BOOLEAN NOT NULL DEFAULT 0,
    work_date DATE NOT NULL,
    duration_days INTEGER NOT NULL DEFAULT 1,
    shift VARCHAR(24) NOT NULL DEFAULT 'full_day'
        CHECK (shift IN ('morning', 'afternoon', 'full_day', 'flexible')),
    start_time VARCHAR(10) NOT NULL DEFAULT '08:00',
    hours_per_day FLOAT NOT NULL DEFAULT 8.0,
    workers_needed INTEGER NOT NULL DEFAULT 1,
    locality_id INTEGER NOT NULL REFERENCES localities(id),
    status VARCHAR(24) NOT NULL DEFAULT 'open'
        CHECK (status IN ('open', 'filled', 'in_progress', 'completed', 'cancelled')),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS job_skills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    skill_id INTEGER NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    is_mandatory BOOLEAN NOT NULL DEFAULT 1,
    UNIQUE (job_id, skill_id)
);

CREATE TABLE IF NOT EXISTS engagements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    worker_id INTEGER NOT NULL REFERENCES worker_profiles(id) ON DELETE CASCADE,
    initiated_by VARCHAR(20) NOT NULL CHECK (initiated_by IN ('worker', 'employer')),
    status VARCHAR(24) NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'accepted', 'declined', 'withdrawn', 'completed')),
    proposed_wage INTEGER,
    match_score FLOAT,
    match_explanation JSON,
    contact_shared BOOLEAN NOT NULL DEFAULT 0,
    message VARCHAR(255),
    worker_rating INTEGER CHECK (worker_rating BETWEEN 1 AND 5),
    employer_rating INTEGER CHECK (employer_rating BETWEEN 1 AND 5),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (job_id, worker_id)
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    type VARCHAR(40) NOT NULL,
    title VARCHAR(160) NOT NULL,
    message VARCHAR(300) NOT NULL,
    related_job_id INTEGER,
    related_engagement_id INTEGER,
    is_read BOOLEAN NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reporter_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    target_type VARCHAR(20) NOT NULL CHECK (target_type IN ('job', 'user')),
    target_id INTEGER NOT NULL,
    reason VARCHAR(120) NOT NULL,
    details VARCHAR(400),
    status VARCHAR(20) NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'reviewed')),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
