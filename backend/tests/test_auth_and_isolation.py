import uuid
import pyotp


def _register_org(client, prefix: str, plan_tier: str = "professional"):
    email = f"{prefix}_{uuid.uuid4().hex[:8]}@testagency.example"
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "first_name": "Test",
            "last_name": "Owner",
            "organization_name": f"Agency {prefix} {uuid.uuid4().hex[:6]}",
            "plan_tier": plan_tier,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json(), email


def test_auth_lifecycle_and_mfa(client):
    data, email = _register_org(client, "authflow")
    token = data["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Verify email
    v_resp = client.post(f"/api/v1/auth/verify-email?token={data['email_verification_token']}")
    assert v_resp.status_code == 200

    # Check /me
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["user"]["is_email_verified"] is True

    # Setup & enable MFA
    mfa_setup = client.post("/api/v1/auth/mfa/setup", headers=headers)
    assert mfa_setup.status_code == 200
    secret = mfa_setup.json()["secret"]
    totp = pyotp.TOTP(secret)

    mfa_en = client.post("/api/v1/auth/mfa/enable", headers=headers, json={"code": totp.now()})
    assert mfa_en.status_code == 200

    # Login without MFA code must fail with MFA_REQUIRED
    login_no_mfa = client.post("/api/v1/auth/login", json={"email": email, "password": "StrongPassword123!"})
    assert login_no_mfa.status_code == 401
    assert login_no_mfa.json()["detail"] == "MFA_REQUIRED"

    # Login with valid MFA code succeeds
    login_ok = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword123!", "mfa_code": totp.now()},
    )
    assert login_ok.status_code == 200

    # Password reset flow
    pr_req = client.post("/api/v1/auth/password-reset/request", json={"email": email})
    assert pr_req.status_code == 200
    reset_tok = pr_req.json()["reset_token_dev"]
    assert reset_tok
    pr_conf = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": reset_tok, "new_password": "NewStrongPassword456!"},
    )
    assert pr_conf.status_code == 200


def test_multi_tenant_isolation(client):
    org_a, _ = _register_org(client, "tenantA")
    org_b, _ = _register_org(client, "tenantB")

    headers_a = {"Authorization": f"Bearer {org_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {org_b['access_token']}"}

    # Org A creates an employer group
    eg_resp = client.post(
        "/api/v1/employers",
        headers=headers_a,
        json={"name": "Confidential Client A", "employer_code": "CONFA-01", "tax_id": "11-2233445"},
    )
    assert eg_resp.status_code == 201
    eg_id = eg_resp.json()["id"]
    assert eg_resp.json()["tax_id_masked"] == "**-***3445"

    # Org B MUST NOT see Org A's employer group in list or by direct ID
    list_b = client.get("/api/v1/employers", headers=headers_b)
    assert list_b.status_code == 200
    assert all(e["id"] != eg_id for e in list_b.json())

    direct_b = client.get(f"/api/v1/employers/{eg_id}", headers=headers_b)
    assert direct_b.status_code == 404

    del_b = client.delete(f"/api/v1/employers/{eg_id}", headers=headers_b)
    assert del_b.status_code == 404


def test_rbac_read_only_and_non_super_admin(client):
    org_a, _ = _register_org(client, "rbac")
    owner_headers = {"Authorization": f"Bearer {org_a['access_token']}"}

    # Non-super-admin cannot access Super Admin dashboard
    admin_attempt = client.get("/api/v1/admin/overview", headers=owner_headers)
    assert admin_attempt.status_code == 403

    # Invite a read_only user
    ro_email = f"readonly_{uuid.uuid4().hex[:8]}@testagency.example"
    inv = client.post(
        "/api/v1/organizations/invitations",
        headers=owner_headers,
        json={"email": ro_email, "role": "read_only"},
    )
    assert inv.status_code == 201
    inv_token = inv.json()["token"]

    acc = client.post(
        "/api/v1/organizations/invitations/accept",
        json={"token": inv_token, "first_name": "Read", "last_name": "Only", "password": "ReadOnlyPass123!"},
    )
    assert acc.status_code == 200

    ro_login = client.post("/api/v1/auth/login", json={"email": ro_email, "password": "ReadOnlyPass123!"})
    assert ro_login.status_code == 200
    ro_headers = {"Authorization": f"Bearer {ro_login.json()['access_token']}"}

    # Read-only user CAN read employers, CANNOT create employers
    assert client.get("/api/v1/employers", headers=ro_headers).status_code == 200
    create_attempt = client.post(
        "/api/v1/employers",
        headers=ro_headers,
        json={"name": "Blocked Corp", "employer_code": "BLK-01"},
    )
    assert create_attempt.status_code == 403
