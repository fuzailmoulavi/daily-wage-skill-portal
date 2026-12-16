"""API integration tests covering 4-role auth, RBAC ownership, lifecycles, personalization & intelligence."""

from fastapi.testclient import TestClient


def _demo_headers(client: TestClient, account_id: int) -> dict[str, str]:
    resp = client.post("/api/v1/auth/demo-login", json={"account_id": account_id})
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_4role_reference_endpoints(client: TestClient) -> None:
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    tax = client.get("/api/v1/reference/taxonomy").json()
    assert len(tax["sectors"]) == 3
    assert len(tax["skills"]) == 13
    assert len(tax["professional_specializations"]) == 5
    assert "B.Arch" in tax["standard_qualifications"]

    demo = client.get("/api/v1/demo/profiles").json()
    assert len(demo["workers"]) == 12
    assert len(demo["employers"]) == 4
    assert len(demo["clients"]) == 3
    assert len(demo["professionals"]) == 5


def test_separate_role_registration_and_server_rbac_enforcement(
    client: TestClient,
) -> None:
    """Verify Slide 05 separate role accounts and Slide 09 server-side RBAC + ownership."""
    locs = client.get("/api/v1/reference/localities").json()
    skills = client.get("/api/v1/reference/taxonomy").json()["skills"]

    # Register one person as a Worker account
    w_resp = client.post(
        "/api/v1/auth/register",
        json={
            "role": "worker",
            "login_identifier": "farhan_worker",
            "password": "pass1234",
            "full_name": "Farhan Shaikh",
            "phone": "+91-98450-12345",
            "locality_id": locs[0]["id"],
            "expected_daily_wage": 750,
            "skill_ids": [skills[0]["id"]],
        },
    )
    assert w_resp.status_code == 201
    worker_token = w_resp.json()["access_token"]
    worker_headers = {"Authorization": f"Bearer {worker_token}"}

    # Same phone registers a SEPARATE Employer account (isolated role & credentials)
    e_resp = client.post(
        "/api/v1/auth/register",
        json={
            "role": "employer",
            "login_identifier": "farhan_employer",
            "password": "pass5678",
            "full_name": "Farhan Shaikh",
            "phone": "+91-98450-12345",
            "locality_id": locs[0]["id"],
            "employer_type": "contractor",
            "organization_name": "Farhan Works",
        },
    )
    assert e_resp.status_code == 201
    assert e_resp.json()["account"]["user_id"] == w_resp.json()["account"]["user_id"]
    assert e_resp.json()["account"]["account_id"] != w_resp.json()["account"]["account_id"]
    assert e_resp.json()["account"]["role"] == "employer"

    # Unauthenticated protected calls return 401
    unauth = client.post(
        "/api/v1/jobs",
        json={
            "title": "Blocked Job",
            "sector": "construction",
            "daily_wage": 800,
            "work_date": "2026-12-19",
            "locality_id": locs[0]["id"],
            "skills": [{"skill_id": skills[0]["id"], "is_mandatory": True}],
        },
    )
    assert unauth.status_code == 401

    # Worker trying to post a daily job gets 403 Forbidden
    forbidden_post = client.post(
        "/api/v1/jobs",
        headers=worker_headers,
        json={
            "title": "Worker Cannot Post",
            "sector": "construction",
            "daily_wage": 800,
            "work_date": "2026-12-19",
            "locality_id": locs[0]["id"],
            "skills": [{"skill_id": skills[0]["id"], "is_mandatory": True}],
        },
    )
    assert forbidden_post.status_code == 403

    # Worker trying to apply to a professional project gets 403 Forbidden
    projects = client.get("/api/v1/projects").json()
    forbidden_proj = client.post(
        "/api/v1/engagements",
        headers=worker_headers,
        json={"opportunity_type": "project", "project_id": projects[0]["id"]},
    )
    assert forbidden_proj.status_code == 403


def test_daily_job_lifecycle_phone_privacy_and_reviews(client: TestClient) -> None:
    demo = client.get("/api/v1/demo/profiles").json()
    skills = client.get("/api/v1/reference/taxonomy").json()["skills"]
    locs = client.get("/api/v1/reference/localities").json()

    carpentry = next(s for s in skills if s["slug"] == "carpentry")
    employer = demo["employers"][0]
    ramesh = next(w for w in demo["workers"] if w["name"] == "Ramesh Achari")

    emp_headers = _demo_headers(client, employer["account_id"])
    ramesh_headers = _demo_headers(client, ramesh["account_id"])

    job_resp = client.post(
        "/api/v1/jobs",
        headers=emp_headers,
        json={
            "title": "Teak Door Frame Fitting",
            "sector": "construction",
            "daily_wage": 1000,
            "work_date": "2026-12-18",
            "locality_id": locs[0]["id"],
            "skills": [{"skill_id": carpentry["id"], "is_mandatory": True}],
        },
    )
    assert job_resp.status_code == 201
    job = job_resp.json()

    # Worker applies -> phone stays hidden
    app_resp = client.post(
        "/api/v1/engagements",
        headers=ramesh_headers,
        json={
            "opportunity_type": "job",
            "job_id": job["id"],
            "proposed_amount": 1000,
            "message": "Available on Friday.",
        },
    )
    assert app_resp.status_code == 201
    eng = app_resp.json()
    assert eng["contact_shared"] is False
    assert eng["owner_contact_phone"] is None

    # Worker cannot accept their own application (403)
    bad_accept = client.patch(
        f"/api/v1/engagements/{eng['id']}/respond",
        headers=ramesh_headers,
        json={"status": "accepted"},
    )
    assert bad_accept.status_code == 403

    # Employer accepts -> phones unlock
    acc_resp = client.patch(
        f"/api/v1/engagements/{eng['id']}/respond",
        headers=emp_headers,
        json={"status": "accepted"},
    )
    assert acc_resp.status_code == 200
    assert acc_resp.json()["contact_shared"] is True
    assert acc_resp.json()["candidate_contact_phone"] is not None
    assert acc_resp.json()["opportunity_status"] == "filled"

    # Complete with review
    comp_resp = client.patch(
        f"/api/v1/engagements/{eng['id']}/respond",
        headers=emp_headers,
        json={"status": "completed", "rating": 5, "review_comment": "Clean work!"},
    )
    assert comp_resp.status_code == 200
    assert comp_resp.json()["status"] == "completed"
    assert comp_resp.json()["my_review_submitted"] is True


def test_client_project_and_professional_portfolio_workflow(
    client: TestClient,
) -> None:
    demo = client.get("/api/v1/demo/profiles").json()
    locs = client.get("/api/v1/reference/localities").json()

    cli = demo["clients"][0]
    ayesha = next(p for p in demo["professionals"] if p["name"] == "Ar. Ayesha Kazia")

    cli_headers = _demo_headers(client, cli["account_id"])
    prof_headers = _demo_headers(client, ayesha["account_id"])

    # Professional adds portfolio item & verification doc
    port_resp = client.post(
        f"/api/v1/professionals/{ayesha['profile_id']}/portfolio",
        headers=prof_headers,
        json={
            "title": "Shirali Eco Farmhouse",
            "category": "architect",
            "location_name": "Shirali",
            "completion_year": 2026,
            "project_value_inr": 4200000,
            "summary": "Passive cooling courtyard home with rainwater harvesting.",
        },
    )
    assert port_resp.status_code == 201

    # Client creates a project
    proj_resp = client.post(
        "/api/v1/projects",
        headers=cli_headers,
        json={
            "title": "2-Storey Boutique Office Architecture",
            "specialization": "architect",
            "scope_summary": "Complete floor plans and COA-approved municipal drawings.",
            "budget_min": 70000,
            "budget_max": 115000,
            "start_date": "2026-12-23",
            "duration_weeks": 5,
            "locality_id": locs[2]["id"],
            "required_qualifications": ["B.Arch"],
            "required_licenses": ["COA Registered"],
        },
    )
    assert proj_resp.status_code == 201
    proj = proj_resp.json()

    recs = client.get(
        f"/api/v1/projects/{proj['id']}/recommendations", headers=cli_headers
    ).json()
    assert recs["eligible_matches"][0]["professional"]["name"] == "Ar. Ayesha Kazia"
    assert any(
        ex["professional"]["name"] == "Naveed Design Studio"
        for ex in recs["excluded_candidates"]
    )


def test_personalization_preferences_intelligence_and_reports(
    client: TestClient,
) -> None:
    demo = client.get("/api/v1/demo/profiles").json()
    emp_headers = _demo_headers(client, demo["employers"][0]["account_id"])

    # Invalid weight sum must fail 422
    bad_pref = client.put(
        "/api/v1/preferences/daily_wage",
        headers=emp_headers,
        json={
            "weights": {
                "skill": 0.80,
                "distance": 0.50,
                "wage": 0.10,
                "experience": 0.10,
                "availability": 0.10,
            },
            "hard_filters": {},
        },
    )
    assert bad_pref.status_code == 422

    # Valid Slide 12 Employer example weights
    good_pref = client.put(
        "/api/v1/preferences/daily_wage",
        headers=emp_headers,
        json={
            "weights": {
                "skill": 0.45,
                "experience": 0.25,
                "distance": 0.10,
                "wage": 0.10,
                "availability": 0.10,
            },
            "hard_filters": {"max_distance_km": 12, "verified_only": True},
        },
    )
    assert good_pref.status_code == 200
    assert good_pref.json()["is_custom"] is True
    assert good_pref.json()["weights"]["skill"] == 0.45

    reset_pref = client.delete("/api/v1/preferences/daily_wage", headers=emp_headers)
    assert reset_pref.status_code == 200
    assert reset_pref.json()["is_custom"] is False

    # Intelligence endpoints
    inter = client.post(
        "/api/v1/intelligence/interactions",
        headers=emp_headers,
        json={
            "context": "daily_wage",
            "entity_type": "worker",
            "entity_id": 1,
            "action": "view",
        },
    )
    assert inter.status_code == 201
    summary = client.get("/api/v1/intelligence/summary").json()
    assert summary["total_interactions"] >= 1
    assert summary["ml_active"] is False

    forecast = client.get("/api/v1/intelligence/forecast").json()
    assert len(forecast["daily_wage_series"]) == 4
    assert len(forecast["professional_series"]) == 3

    eval_data = client.get("/api/v1/evaluation/compare").json()
    assert eval_data["total_cases"] == 8
    assert eval_data["engine_top1_accuracy"] == 1.0
