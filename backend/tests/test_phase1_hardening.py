import uuid
from app.services.email_service import send_verification_email, send_password_reset_email


def test_security_headers_present(client):
    resp = client.get("/api/v1/public/health")
    assert resp.status_code == 200
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert resp.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"


def test_refresh_token_and_invalid_token_rejection(client):
    email = f"refresh_{uuid.uuid4().hex[:8]}@testagency.example"
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "first_name": "Ref",
            "last_name": "Tester",
            "organization_name": f"Refresh Org {uuid.uuid4().hex[:5]}",
        },
    )
    assert reg.status_code == 201
    refresh_tok = reg.json()["refresh_token"]

    # Valid refresh returns fresh access token
    ref_ok = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_tok})
    assert ref_ok.status_code == 200
    assert ref_ok.json()["access_token"]

    # Using access token as refresh token must fail
    ref_bad = client.post("/api/v1/auth/refresh", json={"refresh_token": reg.json()["access_token"]})
    assert ref_bad.status_code == 401

    # Tampered bearer token rejected
    bad_me = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"})
    assert bad_me.status_code == 401


def test_suspended_organization_blocked_immediately(client):
    # Register a new tenant
    email = f"suspend_{uuid.uuid4().hex[:8]}@testagency.example"
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "first_name": "Sus",
            "last_name": "Tenant",
            "organization_name": f"Suspend Org {uuid.uuid4().hex[:5]}",
        },
    ).json()
    tenant_headers = {"Authorization": f"Bearer {reg['access_token']}"}
    org_id = reg["organization"]["id"]

    # Super Admin suspends the tenant
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@benefitsync.ai", "password": "AdminPass123!"},
    ).json()
    admin_headers = {"Authorization": f"Bearer {admin_login['access_token']}"}

    sus = client.patch(
        f"/api/v1/admin/organizations/{org_id}/status",
        headers=admin_headers,
        json={"status": "suspended"},
    )
    assert sus.status_code == 200

    # Existing tenant token MUST be blocked immediately on API access
    blocked_api = client.get("/api/v1/employers", headers=tenant_headers)
    assert blocked_api.status_code == 403

    # Login attempt MUST also be blocked
    blocked_login = client.post("/api/v1/auth/login", json={"email": email, "password": "StrongPassword123!"})
    assert blocked_login.status_code == 403


def test_email_service_dev_fallback():
    r1 = send_verification_email("user@example.com", "Alex", "tok_123")
    assert r1["status"] == "logged_only"
    r2 = send_password_reset_email("user@example.com", "Alex", "tok_456")
    assert r2["status"] == "logged_only"
