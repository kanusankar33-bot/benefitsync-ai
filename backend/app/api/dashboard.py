from collections import Counter, defaultdict
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import AuthContext, get_current_context
from app.database import get_db
from app.models.benefits import BenefitEnrollment, Employee, EmployerGroup
from app.models.imports import ImportJob
from app.models.operations import AuditLog
from app.models.reconciliation import ReconciliationJob, ReconciliationResult
from app.models.validation import ValidationResult

router = APIRouter(prefix="/dashboard", tags=["Executive Dashboard"])


@router.get("/summary")
def get_dashboard_summary(
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    org_id = ctx.org_id

    employers = db.query(EmployerGroup).filter(EmployerGroup.organization_id == org_id).all()
    emp_name_map = {str(e.id): e.name for e in employers}

    total_employers = len(employers)
    total_employees = db.query(Employee).filter(Employee.organization_id == org_id).count()
    total_enrollments = db.query(BenefitEnrollment).filter(BenefitEnrollment.organization_id == org_id).count()

    imports = db.query(ImportJob).filter(ImportJob.organization_id == org_id).order_by(ImportJob.created_at.desc()).all()
    files_processed = len(imports)
    total_rows = sum(i.total_rows for i in imports)
    valid_rows = sum(i.valid_rows for i in imports)
    validation_success_rate = round((valid_rows / total_rows) * 100, 1) if total_rows > 0 else 100.0

    val_results = db.query(ValidationResult).filter(ValidationResult.organization_id == org_id).all()
    recon_results = db.query(ReconciliationResult).filter(ReconciliationResult.organization_id == org_id).all()

    open_val = [v for v in val_results if v.status == "open"]
    open_recon = [r for r in recon_results if r.status in ("open", "manual_review")]
    outstanding_discrepancies = len(open_val) + len(open_recon)
    critical_errors = sum(1 for v in open_val if v.severity == "critical") + sum(
        1 for r in open_recon if r.severity == "critical"
    )

    # Time saved estimate grounded strictly in actual rows processed (~1.5 minutes saved per validated/reconciled row)
    estimated_hours_saved = round((total_rows * 1.5) / 60.0, 1) if total_rows > 0 else 0.0

    # Chart 1: Errors by category (normalized so validation & reconciliation share canonical labels)
    CATEGORY_LABELS = {
        "terminated_with_active_coverage": "Terminated With Active Coverage",
        "terminated_active_coverage": "Terminated With Active Coverage",
        "missing_in_census": "Missing In Census",
        "missing_in_enrollment": "Missing In Enrollment",
        "inconsistent_records": "Inconsistent Records",
    }
    cat_counter = Counter(
        CATEGORY_LABELS.get(v.category, v.category.replace("_", " ").title())
        for v in val_results
    )
    for r in recon_results:
        label = CATEGORY_LABELS.get(r.discrepancy_type, r.discrepancy_type.replace("_", " ").title())
        cat_counter[label] += 1
    errors_by_category = [{"category": k, "count": v} for k, v in cat_counter.most_common(8)]

    # Chart 2: Errors by employer
    emp_err_counter = Counter(emp_name_map.get(str(v.employer_group_id), "Unknown") for v in val_results)
    for r in recon_results:
        emp_err_counter[emp_name_map.get(str(r.employer_group_id), "Unknown")] += 1
    errors_by_employer = [{"employer": k, "errors": v} for k, v in emp_err_counter.most_common(8)]

    # Chart 3: Monthly validation volume
    monthly_map = defaultdict(lambda: {"rows": 0, "errors": 0, "imports": 0})
    for imp in imports:
        ym = imp.created_at.strftime("%Y-%m")
        monthly_map[ym]["rows"] += imp.total_rows
        monthly_map[ym]["errors"] += imp.error_count
        monthly_map[ym]["imports"] += 1
    monthly_trends = [
        {"month": k, **monthly_map[k]} for k in sorted(monthly_map.keys())[-6:]
    ]

    # Chart 4: Successful vs failed imports
    import_status_counts = Counter(i.status for i in imports)
    imports_breakdown = [
        {"status": "Approved", "count": import_status_counts.get("approved", 0)},
        {"status": "Validated", "count": import_status_counts.get("validated", 0)},
        {"status": "In Progress", "count": import_status_counts.get("uploaded", 0) + import_status_counts.get("mapped", 0)},
        {"status": "Failed", "count": import_status_counts.get("failed", 0)},
    ]

    # Chart 5: Discrepancies by severity
    sev_counter = Counter(v.severity for v in open_val)
    for r in open_recon:
        sev_counter[r.severity] += 1
    discrepancies_by_severity = [
        {"severity": s.title(), "count": sev_counter.get(s, 0)}
        for s in ("critical", "high", "medium", "low", "informational")
    ]

    # Recent activity from real audit logs
    recent_logs = (
        db.query(AuditLog)
        .filter(AuditLog.organization_id == org_id)
        .order_by(AuditLog.created_at.desc())
        .limit(10)
        .all()
    )
    recent_activity = [
        {
            "id": str(a.id),
            "action": a.action,
            "resource_type": a.resource_type,
            "status": a.status,
            "created_at": a.created_at,
        }
        for a in recent_logs
    ]

    return {
        "kpis": {
            "total_employer_groups": total_employers,
            "total_employees": total_employees,
            "total_benefit_enrollments": total_enrollments,
            "files_processed": files_processed,
            "validation_success_rate": validation_success_rate,
            "outstanding_discrepancies": outstanding_discrepancies,
            "critical_errors": critical_errors,
            "estimated_hours_saved": estimated_hours_saved,
        },
        "charts": {
            "errors_by_category": errors_by_category,
            "errors_by_employer": errors_by_employer,
            "monthly_trends": monthly_trends,
            "imports_breakdown": imports_breakdown,
            "discrepancies_by_severity": discrepancies_by_severity,
        },
        "recent_activity": recent_activity,
    }
