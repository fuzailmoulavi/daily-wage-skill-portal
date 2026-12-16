-- Portable SQL DDL reference for Local Worker Multi-Role Skill-Matching Portal
-- Compatible with SQLite 3 (MVP) and PostgreSQL 15+ (with minor IDENTITY syntax note).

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
    full_name VARCHAR(120) NOT NULL,
    phone VARCHAR(30) NOT NULL,
    locality_id INTEGER NOT NULL REFERENCES localities(id),
    preferred_language VARCHAR(16) NOT NULL DEFAULT 'en',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Separate role-specific account credentials and permissions (one person may register separate role accounts).
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role VARCHAR(20) NOT NULL CHECK (role IN ('worker', 'employer', 'client', 'professional')),
    login_identifier VARCHAR(80) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    is_verified BOOLEAN NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS user_documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    doc_type VARCHAR(60) NOT NULL,
    title VARCHAR(140) NOT NULL,
    reference_number VARCHAR(80) NOT NULL,
    verified_status VARCHAR(24) NOT NULL DEFAULT 'pending'
        CHECK (verified_status IN ('pending', 'verified', 'rejected')),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS worker_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL UNIQUE REFERENCES accounts(id) ON DELETE CASCADE,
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
    account_id INTEGER NOT NULL UNIQUE REFERENCES accounts(id) ON DELETE CASCADE,
    employer_type VARCHAR(30) NOT NULL
        CHECK (employer_type IN ('household', 'contractor', 'business', 'farm')),
    organization_name VARCHAR(140),
    avg_rating FLOAT,
    total_jobs_posted INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS client_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL UNIQUE REFERENCES accounts(id) ON DELETE CASCADE,
    client_type VARCHAR(30) NOT NULL
        CHECK (client_type IN ('homeowner', 'developer', 'business', 'institution')),
    organization_name VARCHAR(140),
    avg_rating FLOAT,
    total_projects_posted INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS professional_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL UNIQUE REFERENCES accounts(id) ON DELETE CASCADE,
    specialization VARCHAR(64) NOT NULL,
    secondary_specializations JSON NOT NULL,
    qualifications JSON NOT NULL,
    licenses JSON NOT NULL,
    experience_years FLOAT NOT NULL DEFAULT 1.0,
    expected_fee INTEGER NOT NULL,
    fee_unit VARCHAR(24) NOT NULL DEFAULT 'per_project'
        CHECK (fee_unit IN ('per_project', 'daily', 'per_sqft')),
    travel_radius_km FLOAT NOT NULL DEFAULT 25.0,
    availability_status VARCHAR(24) NOT NULL DEFAULT 'available'
        CHECK (availability_status IN ('available', 'busy', 'on_leave')),
    completed_projects_count INTEGER NOT NULL DEFAULT 0,
    avg_rating FLOAT,
    bio_note VARCHAR(300)
);

CREATE TABLE IF NOT EXISTS portfolio_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    professional_id INTEGER NOT NULL REFERENCES professional_profiles(id) ON DELETE CASCADE,
    title VARCHAR(160) NOT NULL,
    category VARCHAR(64) NOT NULL,
    location_name VARCHAR(120) NOT NULL,
    completion_year INTEGER NOT NULL,
    project_value_inr INTEGER,
    summary VARCHAR(400) NOT NULL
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

CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id INTEGER NOT NULL REFERENCES client_profiles(id) ON DELETE CASCADE,
    title VARCHAR(180) NOT NULL,
    specialization VARCHAR(64) NOT NULL,
    scope_summary VARCHAR(600) NOT NULL,
    budget_min INTEGER NOT NULL,
    budget_max INTEGER NOT NULL,
    start_date DATE NOT NULL,
    duration_weeks INTEGER NOT NULL DEFAULT 4,
    locality_id INTEGER NOT NULL REFERENCES localities(id),
    required_qualifications JSON NOT NULL,
    required_licenses JSON NOT NULL,
    preferred_specializations JSON NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'open'
        CHECK (status IN ('open', 'active', 'completed', 'cancelled')),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS engagements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    opportunity_type VARCHAR(20) NOT NULL DEFAULT 'job' CHECK (opportunity_type IN ('job', 'project')),
    job_id INTEGER REFERENCES jobs(id) ON DELETE CASCADE,
    project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE,
    worker_id INTEGER REFERENCES worker_profiles(id) ON DELETE CASCADE,
    professional_id INTEGER REFERENCES professional_profiles(id) ON DELETE CASCADE,
    initiated_by VARCHAR(20) NOT NULL CHECK (initiated_by IN ('worker', 'employer', 'client', 'professional')),
    status VARCHAR(24) NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'accepted', 'declined', 'withdrawn', 'completed')),
    proposed_amount INTEGER,
    match_score FLOAT,
    match_explanation JSON,
    contact_shared BOOLEAN NOT NULL DEFAULT 0,
    message VARCHAR(300),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    engagement_id INTEGER NOT NULL REFERENCES engagements(id) ON DELETE CASCADE,
    reviewer_account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    reviewee_account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment VARCHAR(300),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (engagement_id, reviewer_account_id)
);

CREATE TABLE IF NOT EXISTS matching_preferences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    context VARCHAR(32) NOT NULL CHECK (context IN ('daily_wage', 'professional_project')),
    weights JSON NOT NULL,
    hard_filters JSON NOT NULL,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (account_id, context)
);

CREATE TABLE IF NOT EXISTS recommendation_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    context VARCHAR(32) NOT NULL,
    target_type VARCHAR(24) NOT NULL,
    target_id INTEGER NOT NULL,
    ranked_candidate_ids JSON NOT NULL,
    weights_used JSON NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS user_interactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    context VARCHAR(32) NOT NULL,
    entity_type VARCHAR(24) NOT NULL,
    entity_id INTEGER NOT NULL,
    action VARCHAR(24) NOT NULL CHECK (action IN ('view', 'click', 'apply', 'invite', 'accept', 'complete')),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS demand_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    series_type VARCHAR(24) NOT NULL CHECK (series_type IN ('daily_wage', 'professional_project')),
    occupation_key VARCHAR(64) NOT NULL,
    occupation_label VARCHAR(100) NOT NULL,
    locality_id INTEGER NOT NULL REFERENCES localities(id),
    week_start DATE NOT NULL,
    postings_count INTEGER NOT NULL,
    applications_count INTEGER NOT NULL,
    completions_count INTEGER NOT NULL,
    UNIQUE (series_type, occupation_key, locality_id, week_start)
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    type VARCHAR(40) NOT NULL,
    title VARCHAR(160) NOT NULL,
    message VARCHAR(300) NOT NULL,
    related_entity_type VARCHAR(24),
    related_entity_id INTEGER,
    related_engagement_id INTEGER,
    is_read BOOLEAN NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reporter_account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    target_type VARCHAR(24) NOT NULL CHECK (target_type IN ('job', 'project', 'account')),
    target_id INTEGER NOT NULL,
    reason VARCHAR(120) NOT NULL,
    details VARCHAR(400),
    status VARCHAR(20) NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'reviewed')),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
    action VARCHAR(64) NOT NULL,
    resource_type VARCHAR(32) NOT NULL,
    resource_id INTEGER,
    detail VARCHAR(300),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
