import io
import uuid
from openpyxl import Workbook


def _setup_agency_with_employer(client, plan_tier="agency_plus"):
    email = f"ops_{uuid.uuid4().hex[:8]}@testagency.example"
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "first_name": "Ops",
            "last_name": "Lead",
            "organization_name": f"Ops Agency {uuid.uuid4().hex[:6]}",
            "plan_tier": plan_tier,
        },
    ).json()
    headers = {"Authorization": f"Bearer {reg['access_token']}"}
    eg = client.post(
        "/api/v1/employers",
        headers=headers,
        json={"name": "Synth Employer Inc", "employer_code": "SYNTH-01"},
    ).json()
    return headers, eg["id"]


def test_full_import_wizard_validation_and_reconciliation(client):
    headers, eg_id = _setup_agency_with_employer(client)

    # 1. Upload Census CSV with intentional discrepancies (duplicate ID, bad email, invalid date, missing ID, terminated employee)
    census_csv = (
        "Emp ID,First Name,Last Name,DOB,Status,Hire Date,Term Date,Email\n"
        "E-101,Jordan,Rivera,1988-04-12,active,2022-03-01,,jordan@synth.example\n"
        "E-102,Casey,Kim,1985-11-05,terminated,2021-01-10,2026-08-31,casey@synth.example\n"
        "E-103,Taylor,Brooks,not-a-date,active,2024-02-01,,bad-email\n"
        "E-101,Jordan,Rivera,1988-04-12,active,2022-03-01,,jordan@synth.example\n"
        ",NoId,Person,1990-01-01,active,2025-01-01,,noid@synth.example\n"
    ).encode("utf-8")

    up = client.post(
        "/api/v1/imports/upload",
        headers=headers,
        data={"employer_group_id": eg_id, "report_type": "employee_census"},
        files={"file": ("census.csv", census_csv, "text/csv")},
    )
    assert up.status_code == 201, up.text
    imp_id = up.json()["id"]
    mapping = up.json()["suggested_mapping"]
    assert mapping.get("Emp ID") == "employee_code"

    # Save mapping template
    mp = client.post(
        f"/api/v1/imports/{imp_id}/map",
        headers=headers,
        json={"column_mapping": mapping, "save_template_name": "Synth Standard Census"},
    )
    assert mp.status_code == 200

    # Run deterministic validation
    val = client.post(f"/api/v1/imports/{imp_id}/validate", headers=headers)
    assert val.status_code == 200
    findings = val.json()["findings"]
    rule_codes = {f["rule_code"] for f in findings}
    assert "VAL-004" in rule_codes  # Duplicate employee
    assert "VAL-006" in rule_codes  # Missing employee ID
    assert "VAL-003" in rule_codes  # Invalid email
    assert "VAL-002" in rule_codes  # Invalid date

    # Approve census import
    app_resp = client.post(f"/api/v1/imports/{imp_id}/approve", headers=headers)
    assert app_resp.status_code == 200
    assert app_resp.json()["inserted"] >= 3

    # 2. Upload XLSX Benefits Enrollment file (terminated employee active, invalid tier, missing in census, Name+DOB match with diff ID)
    wb = Workbook()
    ws = wb.active
    ws.append(["Employee ID", "First Name", "Last Name", "DOB", "Benefit Category", "Plan Name", "Coverage Tier", "EE Cost", "ER Cost", "Effective Date", "Enrollment Status"])
    ws.append(["E-101", "Jordan", "Rivera", "1988-04-12", "medical", "PPO Gold", "FAM", "300", "700", "2026-01-01", "active"])
    ws.append(["E-102", "Casey", "Kim", "1985-11-05", "medical", "PPO Gold", "EE", "150", "500", "2026-01-01", "active"])
    ws.append(["E-999", "Ghost", "User", "1990-05-05", "medical", "PPO Gold", "BADTIER", "150", "", "2026-01-01", "active"])
    buf = io.BytesIO()
    wb.save(buf)

    up_enr = client.post(
        "/api/v1/imports/upload",
        headers=headers,
        data={"employer_group_id": eg_id, "report_type": "benefits_enrollment"},
        files={"file": ("enrollment.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert up_enr.status_code == 201, up_enr.text
    enr_imp_id = up_enr.json()["id"]

    val_enr = client.post(f"/api/v1/imports/{enr_imp_id}/validate", headers=headers)
    assert val_enr.status_code == 200
    enr_codes = {f["rule_code"] for f in val_enr.json()["findings"]}
    assert "VAL-008" in enr_codes  # Terminated employee with active coverage
    assert "VAL-011" in enr_codes  # Invalid coverage tier
    assert "VAL-014" in enr_codes  # Missing employer contribution
    assert "VAL-015" in enr_codes  # Inconsistent / missing in census

    assert client.post(f"/api/v1/imports/{enr_imp_id}/approve", headers=headers).status_code == 200

    # 3. Run Reconciliation Engine
    rec = client.post(
        "/api/v1/reconciliation/run",
        headers=headers,
        json={"employer_group_id": eg_id, "name": "Test Cross-File Reconciliation"},
    )
    assert rec.status_code == 201, rec.text
    job_data = rec.json()
    assert job_data["discrepancy_count"] >= 2
    assert job_data["critical_errors"] >= 2

    res_list = client.get(f"/api/v1/reconciliation/results?job_id={job_data['id']}", headers=headers).json()
    disc_types = {r["discrepancy_type"] for r in res_list}
    assert "terminated_active_coverage" in disc_types
    assert "missing_in_census" in disc_types

    # Resolve a discrepancy
    first_id = res_list[0]["id"]
    res_patch = client.patch(
        f"/api/v1/reconciliation/results/{first_id}",
        headers=headers,
        json={"status": "resolved", "resolution_notes": "Confirmed termination sent to carrier"},
    )
    assert res_patch.status_code == 200


def test_file_upload_security_and_formula_injection(client):
    headers, eg_id = _setup_agency_with_employer(client)

    # Reject unsupported file extension
    bad_ext = client.post(
        "/api/v1/imports/upload",
        headers=headers,
        data={"employer_group_id": eg_id, "report_type": "employee_census"},
        files={"file": ("payload.exe", b"MZ\x90\x00executable", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    # Reject disguised binary executable named .csv
    bad_bin = client.post(
        "/api/v1/imports/upload",
        headers=headers,
        data={"employer_group_id": eg_id, "report_type": "employee_census"},
        files={"file": ("sneaky.csv", b"MZ\x90\x00binary", "text/csv")},
    )
    assert bad_bin.status_code == 400

    # Formula injection cells must be defanged with leading single quote
    formula_csv = b"Employee ID,First Name,Last Name\nE-1,=CMD|' /C calc'!A0,Smith\n"
    up = client.post(
        "/api/v1/imports/upload",
        headers=headers,
        data={"employer_group_id": eg_id, "report_type": "employee_census"},
        files={"file": ("formula.csv", formula_csv, "text/csv")},
    )
    assert up.status_code == 201
    preview = up.json()["preview_rows"][0]
    assert preview["First Name"].startswith("'")
