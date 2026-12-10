import uuid


def test_subscription_limits_and_stripe_webhook(client):
    # Register on Starter plan (max 5 employer groups, no automated reconciliation, no custom rules)
    email = f"starter_{uuid.uuid4().hex[:8]}@testagency.example"
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "first_name": "Start",
            "last_name": "Agency",
            "organization_name": f"Starter Agency {uuid.uuid4().hex[:6]}",
            "plan_tier": "starter",
        },
    ).json()
    headers = {"Authorization": f"Bearer {reg['access_token']}"}
    org_id = reg["organization"]["id"]

    # Create 5 employer groups (allowed)
    for i in range(5):
        r = client.post(
            "/api/v1/employers",
            headers=headers,
            json={"name": f"Employer {i+1}", "employer_code": f"EMP-{i+1}"},
        )
        assert r.status_code == 201

    # 6th employer group MUST be blocked by backend subscription limit (HTTP 402)
    r6 = client.post(
        "/api/v1/employers",
        headers=headers,
        json={"name": "Employer 6 Blocked", "employer_code": "EMP-6"},
    )
    assert r6.status_code == 402

    # Custom validation rule blocked on Starter (requires Agency Plus)
    cr = client.post(
        "/api/v1/validation/rules",
        headers=headers,
        json={
            "rule_code": "CUST-01",
            "name": "Min Salary",
            "description": "Salary check",
            "conditions": {"field": "salary", "operator": "min_value", "value": "30000"},
            "error_message_template": "Salary too low",
            "recommended_correction": "Verify salary",
        },
    )
    assert cr.status_code == 402

    # Simulate Stripe checkout.session.completed webhook upgrading to agency_plus
    wh = client.post(
        "/api/v1/billing/webhook",
        json={
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "customer": "cus_test_123",
                    "subscription": "sub_test_123",
                    "metadata": {"organization_id": org_id, "plan_tier": "agency_plus", "billing_interval": "monthly"},
                }
            },
        },
    )
    assert wh.status_code == 200

    # Now 6th employer group and custom rule MUST succeed!
    r6_ok = client.post(
        "/api/v1/employers",
        headers=headers,
        json={"name": "Employer 6 Allowed", "employer_code": "EMP-6"},
    )
    assert r6_ok.status_code == 201


def test_reports_exports_dashboard_assistant_and_super_admin(client):
    # Log in as seeded Super Admin (Elena Vance)
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@benefitsync.ai", "password": "AdminPass123!"},
    )
    assert login.status_code == 200, login.text
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # Dashboard metrics from real DB
    dash = client.get("/api/v1/dashboard/summary", headers=headers)
    assert dash.status_code == 200
    assert dash.json()["kpis"]["total_employer_groups"] >= 3

    # Export CSV, XLSX, PDF
    for fmt, ctype in [
        ("csv", "text/csv"),
        ("xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        ("pdf", "application/pdf"),
    ]:
        exp = client.get(f"/api/v1/reports/export/reconciliation?format={fmt}", headers=headers)
        assert exp.status_code == 200
        assert ctype in exp.headers["content-type"]
        assert len(exp.content) > 50

    # BenefitSync Assistant
    ai = client.post("/api/v1/assistant/ask", headers=headers, json={"question": "Summarize my open discrepancies"})
    assert ai.status_code == 200
    assert ai.json()["enabled"] is True
    assert len(ai.json()["answer"]) > 20

    # Super Admin overview
    adm = client.get("/api/v1/admin/overview", headers=headers)
    assert adm.status_code == 200
    assert adm.json()["revenue"]["mrr_usd"] > 0
    assert adm.json()["platform"]["total_organizations"] >= 3
