import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import settings
from app.core.dependencies import AuthContext, enforce_employee_limit, require_permission
from app.database import get_db
from app.models.benefits import BenefitEnrollment, Dependent, Employee, EmployerGroup
from app.models.imports import ImportColumnMapping, ImportFile, ImportJob
from app.models.validation import ValidationResult
from app.services.audit_service import log_audit_event
from app.services.billing_service import refresh_subscription_usage
from app.services.file_parser import (
    apply_column_mapping,
    get_canonical_fields,
    suggest_column_mapping,
    validate_and_parse_upload,
)
from app.services.sftp_service import create_notification
from app.services.validation_engine import parse_date_safe, parse_decimal_safe, run_validation

router = APIRouter(prefix="/imports", tags=["File Imports & Mapping"])

SUPPORTED_REPORT_TYPES = [
    {"key": "employee_census", "label": "Employee Census"},
    {"key": "benefits_enrollment", "label": "Benefits Enrollment"},
    {"key": "medical", "label": "Medical"},
    {"key": "dental", "label": "Dental"},
    {"key": "vision", "label": "Vision"},
    {"key": "life_insurance", "label": "Life Insurance"},
    {"key": "disability", "label": "Disability"},
    {"key": "accident", "label": "Accident"},
    {"key": "critical_illness", "label": "Critical Illness"},
    {"key": "hospital_indemnity", "label": "Hospital Indemnity"},
    {"key": "hsa_fsa", "label": "HSA / FSA"},
    {"key": "dependent_information", "label": "Dependent Information"},
    {"key": "employer_contributions", "label": "Employer Contributions"},
]


class ApplyMappingRequest(BaseModel):
    column_mapping: Dict[str, str]
    save_template_name: Optional[str] = None


class SaveMappingTemplateRequest(BaseModel):
    name: str
    report_type: str
    employer_group_id: Optional[UUID] = None
    mapping_json: Dict[str, str]


@router.get("/report-types")
def list_report_types():
    return SUPPORTED_REPORT_TYPES


@router.get("/canonical-fields/{report_type}")
def list_canonical_fields(report_type: str):
    return get_canonical_fields(report_type)


@router.get("/sample-file/{report_type}")
def download_sample_file(report_type: str):
    """Provide a synthetic fictional CSV file with intentional discrepancies for onboarding & demos."""
    if report_type == "employee_census":
        csv_text = (
            "Employee ID,First Name,Last Name,Date of Birth,Employment Status,Hire Date,Termination Date,Work Email,Department,Job Title,Salary,Employment Classification\n"
            "EMP-1001,Jordan,Rivera,1988-04-12,active,2022-03-01,,jordan.rivera@apexmfg.example,Operations,Plant Manager,92000,full_time\n"
            "EMP-1002,Morgan,Patel,1991-09-23,active,2023-06-15,,morgan.patel@apexmfg.example,Finance,Controller,105000,full_time\n"
            "EMP-1003,Casey,Kim,1985-11-05,terminated,2021-01-10,2026-08-31,casey.kim@apexmfg.example,Sales,Account Exec,78000,full_time\n"
            "EMP-1004,Taylor,Brooks,1994-02-19,active,2024-02-01,,invalid-email-format,Engineering,QA Analyst,81000,full_time\n"
            "EMP-1002,Morgan,Patel,1991-09-23,active,2023-06-15,,morgan.patel@apexmfg.example,Finance,Controller,105000,full_time\n"
            ",Alex,NoId,1990-07-30,active,2025-01-15,,alex.noid@apexmfg.example,HR,Coordinator,62000,full_time\n"
        )
        filename = "sample_employee_census.csv"
    else:
        csv_text = (
            "Employee ID,Benefit Category,Plan Name,Coverage Tier,Employee Contribution,Employer Contribution,Effective Date,Enrollment Status,Carrier Name\n"
            "EMP-1001,medical,BlueCross PPO Gold,FAM,420.00,980.00,2026-01-01,active,BlueCross Shield\n"
            "EMP-1002,medical,BlueCross PPO Gold,EE,145.00,450.00,2026-01-01,active,BlueCross Shield\n"
            "EMP-1003,medical,BlueCross PPO Gold,ES,290.00,710.00,2026-01-01,active,BlueCross Shield\n"
            "EMP-1004,medical,BlueCross PPO Gold,INVALID_TIER,145.00,,2026-01-01,active,BlueCross Shield\n"
            "EMP-9999,medical,BlueCross PPO Gold,EE,145.00,450.00,2026-01-01,active,BlueCross Shield\n"
        )
        filename = "sample_benefits_enrollment.csv"

    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/mappings")
def list_saved_mappings(
    report_type: Optional[str] = None,
    ctx: AuthContext = Depends(require_permission("imports:read")),
    db: Session = Depends(get_db),
):
    q = db.query(ImportColumnMapping).filter(ImportColumnMapping.organization_id == ctx.org_id)
    if report_type:
        q = q.filter(ImportColumnMapping.report_type == report_type)
    items = q.order_by(ImportColumnMapping.updated_at.desc()).all()
    return [
        {
            "id": str(m.id),
            "name": m.name,
            "report_type": m.report_type,
            "employer_group_id": str(m.employer_group_id) if m.employer_group_id else None,
            "mapping_json": m.mapping_json,
            "created_at": m.created_at,
        }
        for m in items
    ]


@router.post("/mappings", status_code=status.HTTP_201_CREATED)
def save_mapping_template(
    payload: SaveMappingTemplateRequest,
    ctx: AuthContext = Depends(require_permission("imports:write")),
    db: Session = Depends(get_db),
):
    m = ImportColumnMapping(
        organization_id=ctx.org_id,
        employer_group_id=payload.employer_group_id,
        name=payload.name.strip(),
        report_type=payload.report_type,
        mapping_json=payload.mapping_json,
    )
    db.add(m)
    db.commit()
    return {"id": str(m.id), "name": m.name, "report_type": m.report_type}


@router.get("")
def list_imports(
    employer_group_id: Optional[UUID] = None,
    ctx: AuthContext = Depends(require_permission("imports:read")),
    db: Session = Depends(get_db),
):
    q = db.query(ImportJob).filter(ImportJob.organization_id == ctx.org_id)
    if employer_group_id:
        q = q.filter(ImportJob.employer_group_id == employer_group_id)
    jobs = q.order_by(ImportJob.created_at.desc()).limit(100).all()
    eg_map = {
        str(eg.id): eg.name
        for eg in db.query(EmployerGroup).filter(EmployerGroup.organization_id == ctx.org_id).all()
    }
    return [
        {
            "id": str(j.id),
            "employer_group_id": str(j.employer_group_id),
            "employer_group_name": eg_map.get(str(j.employer_group_id), "Unknown"),
            "report_type": j.report_type,
            "source_type": j.source_type,
            "status": j.status,
            "version": j.version,
            "total_rows": j.total_rows,
            "valid_rows": j.valid_rows,
            "error_count": j.error_count,
            "critical_count": j.critical_count,
            "filename": j.files[0].original_filename if j.files else None,
            "approved_at": j.approved_at,
            "created_at": j.created_at,
        }
        for j in jobs
    ]


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_import_file(
    employer_group_id: UUID = Form(...),
    report_type: str = Form(...),
    file: UploadFile = File(...),
    ctx: AuthContext = Depends(require_permission("imports:write")),
    db: Session = Depends(get_db),
):
    eg = (
        db.query(EmployerGroup)
        .filter(EmployerGroup.id == employer_group_id, EmployerGroup.organization_id == ctx.org_id)
        .first()
    )
    if not eg:
        raise HTTPException(status_code=404, detail="Employer group not found")

    content = await file.read()
    columns, records, sha256_hash = validate_and_parse_upload(
        file.filename or "upload.csv",
        content,
        max_size_mb=settings.MAX_UPLOAD_SIZE_MB,
    )

    # Save raw file safely in org-scoped upload folder
    org_dir = settings.upload_path / str(ctx.org_id)
    org_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}_{Path_safe(file.filename or 'upload.csv')}"
    (org_dir / stored_name).write_bytes(content)

    # Compute version number for this employer + report_type
    prev_versions = (
        db.query(ImportJob)
        .filter(
            ImportJob.organization_id == ctx.org_id,
            ImportJob.employer_group_id == eg.id,
            ImportJob.report_type == report_type,
        )
        .count()
    )

    suggested_mapping = suggest_column_mapping(columns, report_type)

    job = ImportJob(
        organization_id=ctx.org_id,
        employer_group_id=eg.id,
        created_by_id=ctx.user.id,
        report_type=report_type,
        source_type="upload",
        status="uploaded",
        version=prev_versions + 1,
        total_rows=len(records),
        detected_columns=columns,
        column_mapping=suggested_mapping,
        preview_rows=records[:15],
        parsed_records=records,
    )
    db.add(job)
    db.flush()

    imp_file = ImportFile(
        organization_id=ctx.org_id,
        import_id=job.id,
        original_filename=file.filename or "upload.csv",
        stored_filename=stored_name,
        file_size_bytes=len(content),
        content_type=file.content_type,
        sha256_hash=sha256_hash,
        scan_status="clean",
    )
    db.add(imp_file)
    log_audit_event(
        db,
        action="import.uploaded",
        resource_type="import",
        organization_id=ctx.org_id,
        user_id=ctx.user.id,
        resource_id=str(job.id),
        metadata={"report_type": report_type, "rows": len(records), "size_bytes": len(content)},
    )
    db.commit()

    return {
        "id": str(job.id),
        "employer_group_id": str(job.employer_group_id),
        "report_type": job.report_type,
        "status": job.status,
        "version": job.version,
        "filename": imp_file.original_filename,
        "total_rows": job.total_rows,
        "detected_columns": columns,
        "suggested_mapping": suggested_mapping,
        "canonical_fields": get_canonical_fields(report_type),
        "preview_rows": records[:10],
    }


def Path_safe(name: str) -> str:
    return "".join(c if c.isalnum() or c in (".", "_", "-") else "_" for c in name)[-120:]


@router.get("/{import_id}")
def get_import_detail(
    import_id: UUID,
    ctx: AuthContext = Depends(require_permission("imports:read")),
    db: Session = Depends(get_db),
):
    job = db.query(ImportJob).filter(ImportJob.id == import_id, ImportJob.organization_id == ctx.org_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Import job not found")
    results = (
        db.query(ValidationResult)
        .filter(ValidationResult.import_id == job.id, ValidationResult.organization_id == ctx.org_id)
        .order_by(ValidationResult.row_number.asc())
        .all()
    )
    return {
        "id": str(job.id),
        "employer_group_id": str(job.employer_group_id),
        "report_type": job.report_type,
        "status": job.status,
        "version": job.version,
        "filename": job.files[0].original_filename if job.files else None,
        "total_rows": job.total_rows,
        "valid_rows": job.valid_rows,
        "error_count": job.error_count,
        "critical_count": job.critical_count,
        "detected_columns": job.detected_columns,
        "column_mapping": job.column_mapping,
        "canonical_fields": get_canonical_fields(job.report_type),
        "preview_rows": job.preview_rows[:15],
        "validation_results": [
            {
                "id": str(r.id),
                "rule_code": r.rule_code,
                "rule_name": r.rule_name,
                "category": r.category,
                "severity": r.severity,
                "row_number": r.row_number,
                "employee_code": r.employee_code,
                "field_name": r.field_name,
                "observed_value": r.observed_value,
                "error_message": r.error_message,
                "recommended_correction": r.recommended_correction,
                "status": r.status,
            }
            for r in results
        ],
    }


@router.post("/{import_id}/map")
def map_import_columns(
    import_id: UUID,
    payload: ApplyMappingRequest,
    ctx: AuthContext = Depends(require_permission("imports:write")),
    db: Session = Depends(get_db),
):
    job = db.query(ImportJob).filter(ImportJob.id == import_id, ImportJob.organization_id == ctx.org_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Import job not found")

    job.column_mapping = payload.column_mapping
    job.status = "mapped"
    mapped_preview = apply_column_mapping((job.parsed_records or [])[:15], payload.column_mapping)

    if payload.save_template_name:
        db.add(
            ImportColumnMapping(
                organization_id=ctx.org_id,
                employer_group_id=job.employer_group_id,
                name=payload.save_template_name.strip(),
                report_type=job.report_type,
                mapping_json=payload.column_mapping,
            )
        )
    db.commit()
    return {
        "id": str(job.id),
        "status": job.status,
        "column_mapping": job.column_mapping,
        "mapped_preview": mapped_preview[:10],
    }


@router.post("/{import_id}/validate")
def validate_import(
    import_id: UUID,
    ctx: AuthContext = Depends(require_permission("validation:write")),
    db: Session = Depends(get_db),
):
    job = db.query(ImportJob).filter(ImportJob.id == import_id, ImportJob.organization_id == ctx.org_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Import job not found")

    eg = db.query(EmployerGroup).filter(EmployerGroup.id == job.employer_group_id, EmployerGroup.organization_id == ctx.org_id).first()
    if not eg:
        raise HTTPException(status_code=404, detail="Employer group not found")

    mapped = apply_column_mapping(job.parsed_records or [], job.column_mapping or {})
    filename = job.files[0].original_filename if job.files else "upload"

    findings, summary = run_validation(
        db=db,
        organization_id=ctx.org_id,
        employer_group=eg,
        report_type=job.report_type,
        mapped_records=mapped,
        import_id=job.id,
        source_file=filename,
    )

    job.valid_rows = summary["valid_rows"]
    job.error_count = summary["error_count"]
    job.critical_count = summary["critical_count"]
    job.status = "validated"

    if summary["critical_count"] > 0:
        create_notification(
            db,
            organization_id=ctx.org_id,
            category="critical_error",
            severity="critical",
            title=f"{summary['critical_count']} critical validation errors detected",
            message=f"Import '{filename}' for {eg.name} found {summary['error_count']} total discrepancies ({summary['critical_count']} critical).",
        )

    log_audit_event(
        db,
        action="import.validated",
        resource_type="import",
        organization_id=ctx.org_id,
        user_id=ctx.user.id,
        resource_id=str(job.id),
        metadata={"errors": summary["error_count"], "critical": summary["critical_count"]},
    )
    db.commit()

    return {
        "import_id": str(job.id),
        "status": job.status,
        "summary": summary,
        "findings": [
            {
                "id": str(f.id),
                "rule_code": f.rule_code,
                "rule_name": f.rule_name,
                "category": f.category,
                "severity": f.severity,
                "row_number": f.row_number,
                "employee_code": f.employee_code,
                "field_name": f.field_name,
                "observed_value": f.observed_value,
                "error_message": f.error_message,
                "recommended_correction": f.recommended_correction,
                "status": f.status,
            }
            for f in findings
        ],
    }


@router.post("/{import_id}/approve")
def approve_and_commit_import(
    import_id: UUID,
    ctx: AuthContext = Depends(require_permission("imports:write")),
    db: Session = Depends(get_db),
):
    job = db.query(ImportJob).filter(ImportJob.id == import_id, ImportJob.organization_id == ctx.org_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Import job not found")

    eg = db.query(EmployerGroup).filter(EmployerGroup.id == job.employer_group_id, EmployerGroup.organization_id == ctx.org_id).first()
    if not eg:
        raise HTTPException(status_code=404, detail="Employer group not found")

    mapped = apply_column_mapping(job.parsed_records or [], job.column_mapping or {})
    filename = job.files[0].original_filename if job.files else "upload"

    inserted = 0
    updated = 0
    skipped = 0

    if job.report_type == "employee_census":
        # Count genuinely new employees for plan limit enforcement
        existing_map = {
            e.employee_code.strip().upper(): e
            for e in db.query(Employee)
            .filter(Employee.organization_id == ctx.org_id, Employee.employer_group_id == eg.id)
            .all()
        }
        new_codes = {
            (r.get("employee_code") or "").strip().upper()
            for r in mapped
            if (r.get("employee_code") or "").strip() and (r.get("employee_code") or "").strip().upper() not in existing_map
        }
        if new_codes:
            enforce_employee_limit(db, ctx.org_id, additional_count=len(new_codes))

        for rec in mapped:
            code = (rec.get("employee_code") or "").strip()
            if not code or not rec.get("first_name") or not rec.get("last_name"):
                skipped += 1
                continue
            dob, _ = parse_date_safe(rec.get("date_of_birth"))
            hire, _ = parse_date_safe(rec.get("hire_date"))
            term, _ = parse_date_safe(rec.get("termination_date"))
            elig, _ = parse_date_safe(rec.get("eligibility_date"))
            sal, _ = parse_decimal_safe(rec.get("salary"))
            hrs, _ = parse_decimal_safe(rec.get("work_hours"))

            key = code.upper()
            if key in existing_map:
                emp = existing_map[key]
                emp.first_name = rec.get("first_name") or emp.first_name
                emp.last_name = rec.get("last_name") or emp.last_name
                emp.employment_status = (rec.get("employment_status") or emp.employment_status).lower()
                emp.work_email = rec.get("work_email") or emp.work_email
                emp.department = rec.get("department") or emp.department
                emp.job_title = rec.get("job_title") or emp.job_title
                emp.date_of_birth = dob or emp.date_of_birth
                emp.hire_date = hire or emp.hire_date
                emp.termination_date = term or emp.termination_date
                emp.source_import_id = job.id
                updated += 1
            else:
                emp = Employee(
                    organization_id=ctx.org_id,
                    employer_group_id=eg.id,
                    employee_code=code,
                    external_id=rec.get("external_id"),
                    first_name=rec.get("first_name"),
                    middle_name=rec.get("middle_name"),
                    last_name=rec.get("last_name"),
                    date_of_birth=dob,
                    employment_status=(rec.get("employment_status") or "active").lower(),
                    hire_date=hire,
                    termination_date=term,
                    work_email=rec.get("work_email"),
                    personal_email=rec.get("personal_email"),
                    phone_number=rec.get("phone_number"),
                    department=rec.get("department"),
                    job_title=rec.get("job_title"),
                    location=rec.get("location"),
                    salary=sal,
                    employment_classification=rec.get("employment_classification") or "full_time",
                    work_hours=hrs,
                    eligibility_date=elig,
                    source_import_id=job.id,
                )
                db.add(emp)
                existing_map[key] = emp
                inserted += 1

    elif job.report_type == "dependent_information":
        emp_map = {
            e.employee_code.strip().upper(): e
            for e in db.query(Employee)
            .filter(Employee.organization_id == ctx.org_id, Employee.employer_group_id == eg.id)
            .all()
        }
        for rec in mapped:
            code = (rec.get("employee_code") or "").strip()
            if not code or not rec.get("first_name") or not rec.get("last_name"):
                skipped += 1
                continue
            dob, _ = parse_date_safe(rec.get("date_of_birth"))
            emp = emp_map.get(code.upper())
            db.add(
                Dependent(
                    organization_id=ctx.org_id,
                    employer_group_id=eg.id,
                    employee_id=emp.id if emp else None,
                    employee_code_ref=code,
                    first_name=rec.get("first_name"),
                    last_name=rec.get("last_name"),
                    relationship_type=(rec.get("relationship_type") or "dependent").lower(),
                    date_of_birth=dob,
                    source_import_id=job.id,
                )
            )
            inserted += 1

    else:
        emp_map = {
            e.employee_code.strip().upper(): e
            for e in db.query(Employee)
            .filter(Employee.organization_id == ctx.org_id, Employee.employer_group_id == eg.id)
            .all()
        }
        for rec in mapped:
            code = (rec.get("employee_code") or "").strip()
            if not code:
                skipped += 1
                continue
            eff, _ = parse_date_safe(rec.get("effective_date"))
            term, _ = parse_date_safe(rec.get("termination_date"))
            ee_c, _ = parse_decimal_safe(rec.get("employee_contribution"))
            er_c, _ = parse_decimal_safe(rec.get("employer_contribution"))
            cov_amt, _ = parse_decimal_safe(rec.get("coverage_amount"))
            emp = emp_map.get(code.upper())
            cat = (rec.get("benefit_category") or job.report_type).strip().lower()
            db.add(
                BenefitEnrollment(
                    organization_id=ctx.org_id,
                    employer_group_id=eg.id,
                    employee_id=emp.id if emp else None,
                    employee_code=code,
                    benefit_category=cat,
                    plan_name=rec.get("plan_name") or f"{cat.title()} Plan",
                    coverage_tier=rec.get("coverage_tier") or "EE",
                    coverage_amount=cov_amt,
                    employee_contribution=ee_c,
                    employer_contribution=er_c,
                    effective_date=eff,
                    termination_date=term,
                    enrollment_status=(rec.get("enrollment_status") or "active").lower(),
                    carrier_name=rec.get("carrier_name"),
                    source_file_name=filename,
                    source_import_id=job.id,
                )
            )
            inserted += 1

    job.status = "approved"
    job.approved_at = datetime.now(timezone.utc)
    # Persist canonical mapped records for subsequent cross-file reconciliations
    job.parsed_records = mapped

    refresh_subscription_usage(db, ctx.org_id)
    create_notification(
        db,
        organization_id=ctx.org_id,
        category="import_complete",
        severity="info",
        title=f"Import approved for {eg.name}",
        message=f"Processed '{filename}': {inserted} inserted, {updated} updated, {skipped} skipped.",
    )
    log_audit_event(
        db,
        action="import.approved",
        resource_type="import",
        organization_id=ctx.org_id,
        user_id=ctx.user.id,
        resource_id=str(job.id),
        metadata={"inserted": inserted, "updated": updated, "skipped": skipped},
    )
    db.commit()

    return {
        "import_id": str(job.id),
        "status": job.status,
        "inserted": inserted,
        "updated": updated,
        "skipped": skipped,
    }
