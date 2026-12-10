"""End-to-end API integration tests covering registration, matching, privacy, and workflow."""

from fastapi.testclient import TestClient


def test_health_and_reference_endpoints(client: TestClient) -> None:
    """Health, taxonomy, localities, and demo switcher endpoints should return seeded data."""
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    taxonomy = client.get("/api/v1/reference/taxonomy")
    assert taxonomy.status_code == 200
    tax_data = taxonomy.json()
    assert len(tax_data["sectors"]) == 3
    assert len(tax_data["skills"]) == 13

    localities = client.get("/api/v1/reference/localities")
    assert localities.status_code == 200
    assert len(localities.json()) == 12

    demo = client.get("/api/v1/demo/profiles")
    assert demo.status_code == 200
    assert len(demo.json()["workers"]) == 12
    assert len(demo.json()["employers"]) == 4


def test_worker_registration_and_phone_privacy(client: TestClient) -> None:
    """Phone numbers should remain masked in public views and visible only to self."""
    skills = client.get("/api/v1/reference/taxonomy").json()["skills"]
    painting_skill = next(s for s in skills if s["slug"] == "painting")
    localities = client.get("/api/v1/reference/localities").json()

    create_resp = client.post(
        "/api/v1/workers",
        json={
            "name": "Farhan Shaikh",
            "phone": "+91-98450-12345",
            "locality_id": localities[0]["id"],
            "experience_years": 3.5,
            "expected_daily_wage": 750,
            "wage_negotiable": True,
            "travel_radius_km": 10.0,
            "availability_status": "available",
            "shift_preference": "full_day",
            "available_weekdays": ["mon", "tue", "wed", "thu", "fri"],
            "skills": [
                {"skill_id": painting_skill["id"], "is_primary": True, "years_in_skill": 3.5}
            ],
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    worker_id = created["worker_id"]
    user_id = created["user_id"]
    assert created["phone"] == "+91-98450-12345"

    # Public fetch without viewer_user_id must hide raw phone.
    public_resp = client.get(f"/api/v1/workers/{worker_id}")
    assert public_resp.status_code == 200
    assert public_resp.json()["phone"] is None
    assert "*****" in public_resp.json()["masked_phone"]

    # Self fetch unlocks raw phone.
    self_resp = client.get(f"/api/v1/workers/{worker_id}?viewer_user_id={user_id}")
    assert self_resp.status_code == 200
    assert self_resp.json()["phone"] == "+91-98450-12345"


def test_post_job_recommendations_apply_accept_and_complete_lifecycle(
    client: TestClient,
) -> None:
    """Full workflow: post job -> notifications -> apply -> accept (unlock phone) -> complete."""
    skills = client.get("/api/v1/reference/taxonomy").json()["skills"]
    carpentry = next(s for s in skills if s["slug"] == "carpentry")
    localities = client.get("/api/v1/reference/localities").json()
    demo = client.get("/api/v1/demo/profiles").json()

    employer = demo["employers"][0]
    ramesh = next(w for w in demo["workers"] if w["name"] == "Ramesh Achari")

    # 1. Employer posts a new carpentry job on Friday 2026-12-18.
    job_resp = client.post(
        "/api/v1/jobs",
        json={
            "employer_id": employer["profile_id"],
            "title": "Teak Door Frame Fitting",
            "sector": "construction",
            "description": "Fit main entrance door frame and hinges.",
            "daily_wage": 1000,
            "wage_negotiable": False,
            "work_date": "2026-12-18",
            "duration_days": 1,
            "shift": "full_day",
            "start_time": "08:30",
            "hours_per_day": 8.0,
            "workers_needed": 1,
            "locality_id": localities[0]["id"],
            "skills": [{"skill_id": carpentry["id"], "is_mandatory": True}],
        },
    )
    assert job_resp.status_code == 201
    job = job_resp.json()

    # 2. Ramesh should appear as #1 ranked candidate and receive a recommendation notification.
    recs = client.get(f"/api/v1/jobs/{job['id']}/recommendations").json()
    assert recs["eligible_matches"][0]["worker"]["name"] == "Ramesh Achari"

    notifs = client.get(f"/api/v1/notifications?user_id={ramesh['user_id']}").json()
    assert any(n["type"] == "job_recommendation" and n["related_job_id"] == job["id"] for n in notifs)

    # 3. Worker applies -> pending engagement keeps phones locked.
    apply_resp = client.post(
        "/api/v1/engagements",
        json={
            "job_id": job["id"],
            "worker_id": ramesh["profile_id"],
            "initiated_by": "worker",
            "proposed_wage": 1000,
            "message": "I have 10 years of door fitting experience.",
        },
    )
    assert apply_resp.status_code == 201
    eng = apply_resp.json()
    assert eng["status"] == "pending"
    assert eng["contact_shared"] is False
    assert eng["worker_contact_phone"] is None
    assert eng["employer_contact_phone"] is None

    # Duplicate application must return 409 Conflict.
    dup_resp = client.post(
        "/api/v1/engagements",
        json={
            "job_id": job["id"],
            "worker_id": ramesh["profile_id"],
            "initiated_by": "worker",
        },
    )
    assert dup_resp.status_code == 409

    # 4. Employer accepts -> contact phones unlock and job becomes filled.
    accept_resp = client.patch(
        f"/api/v1/engagements/{eng['id']}/respond",
        json={"status": "accepted"},
    )
    assert accept_resp.status_code == 200
    accepted = accept_resp.json()
    assert accepted["status"] == "accepted"
    assert accepted["contact_shared"] is True
    assert accepted["worker_contact_phone"] is not None
    assert accepted["employer_contact_phone"] is not None
    assert accepted["job_status"] == "filled"

    # 5. Mark completed with ratings -> updates completed job count and job status.
    worker_before = client.get(f"/api/v1/workers/{ramesh['profile_id']}").json()
    complete_resp = client.patch(
        f"/api/v1/engagements/{eng['id']}/respond",
        json={"status": "completed", "worker_rating": 5, "employer_rating": 5},
    )
    assert complete_resp.status_code == 200
    completed = complete_resp.json()
    assert completed["status"] == "completed"
    assert completed["job_status"] == "completed"

    worker_after = client.get(f"/api/v1/workers/{ramesh['profile_id']}").json()
    assert worker_after["completed_jobs_count"] == worker_before["completed_jobs_count"] + 1


def test_evaluation_and_safety_report_endpoints(client: TestClient) -> None:
    """Evaluation endpoint and safety reporting endpoints should function cleanly."""
    eval_resp = client.get("/api/v1/evaluation/compare")
    assert eval_resp.status_code == 200
    eval_data = eval_resp.json()
    assert eval_data["total_cases"] == 5
    assert eval_data["engine_top1_accuracy"] == 1.0

    demo = client.get("/api/v1/demo/profiles").json()
    reporter_uid = demo["workers"][0]["user_id"]
    jobs = client.get("/api/v1/jobs").json()

    report_resp = client.post(
        "/api/v1/reports",
        json={
            "reporter_user_id": reporter_uid,
            "target_type": "job",
            "target_id": jobs[0]["id"],
            "reason": "Unclear wage terms",
            "details": "Verify overtime rates before confirming.",
        },
    )
    assert report_resp.status_code == 201
    assert report_resp.json()["status"] == "open"

    reports_list = client.get("/api/v1/reports").json()
    assert len(reports_list) == 1
