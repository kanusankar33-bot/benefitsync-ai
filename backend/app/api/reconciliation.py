from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.dependencies import AuthContext, enforce_feature, require_permission
from app.database import get_db
from app.models.benefits import EmployerGroup
from app.models.reconciliation import ReconciliationJob, ReconciliationResult
from app.services.audit_service import log_audit_event
from app.services.reconciliation_engine import run_reconciliation
from app.services.sftp_service import create_notification

router = APIRouter(prefix="/reconciliation", tags=["Reconciliation Engine"])


class RunReconciliationRequest(BaseModel):
    employer_group_id: UUID
    name: str = "Census vs Benefits Enrollment Reconciliation"
    source_a_type: str = "employee_census"
    source_b_type: str = "benefits_enrollment"
    source_a_import_id: Optional[UUID] = None
    source_b_import_id: Optional[UUID] = None


class ResolveDiscrepancyRequest(BaseModel):
    status: str  # open, manual_review, resolved, ignored
    resolution_notes: Optional[str] = None


@router.get("/jobs")
def list_reconciliation_jobs(
    employer_group_id: Optional[UUID] = None,
    ctx: AuthContext = Depends(require_permission("reconciliation:read")),
    db: Session = Depends(get_db),
):
    q = db.query(ReconciliationJob).filter(ReconciliationJob.organization_id == ctx.org_id)
    if employer_group_id:
        q = q.filter(ReconciliationJob.employer_group_id == employer_group_id)
    eg_map = {
        str(eg.id): eg.name
        for eg in db.query(EmployerGroup).filter(EmployerGroup.organization_id == ctx.org_id).all()
    }
    jobs = q.order_by(ReconciliationJob.created_at.desc()).limit(100).all()
    return [
        {
            "id": str(j.id),
            "employer_group_id": str(j.employer_group_id),
            "employer_group_name": eg_map.get(str(j.employer_group_id), "Unknown"),
            "name": j.name,
            "source_a_type": j.source_a_type,
            "source_b_type": j.source_b_type,
            "status": j.status,
            "total_records_processed": j.total_records_processed,
            "matched_records": j.matched_records,
            "unmatched_records": j.unmatched_records,
            "discrepancy_count": j.discrepancy_count,
            "critical_errors": j.critical_errors,
            "manual_review_count": j.manual_review_count,
            "summary": j.summary_json,
            "created_at": j.created_at,
            "completed_at": j.completed_at,
        }
        for j in jobs
    ]


@router.post("/run", status_code=status.HTTP_201_CREATED)
def trigger_reconciliation(
    payload: RunReconciliationRequest,
    ctx: AuthContext = Depends(require_permission("reconciliation:write")),
    db: Session = Depends(get_db),
):
    enforce_feature(db, ctx.org_id, "automated_reconciliation")
    eg = (
        db.query(EmployerGroup)
        .filter(EmployerGroup.id == payload.employer_group_id, EmployerGroup.organization_id == ctx.org_id)
        .first()
    )
    if not eg:
        raise HTTPException(status_code=404, detail="Employer group not found")

    job = run_reconciliation(
        db=db,
        organization_id=ctx.org_id,
        employer_group=eg,
        user_id=ctx.user.id,
        name=payload.name,
        source_a_type=payload.source_a_type,
        source_b_type=payload.source_b_type,
        source_a_import_id=payload.source_a_import_id,
        source_b_import_id=payload.source_b_import_id,
    )

    if job.critical_errors > 0:
        create_notification(
            db,
            organization_id=ctx.org_id,
            category="reconciliation",
            severity="critical",
            title=f"Reconciliation found {job.critical_errors} critical errors",
            message=f"{job.name} for {eg.name}: {job.discrepancy_count} total discrepancies, {job.manual_review_count} requiring manual review.",
        )

    log_audit_event(
        db,
        action="reconciliation.completed",
        resource_type="reconciliation_job",
        organization_id=ctx.org_id,
        user_id=ctx.user.id,
        resource_id=str(job.id),
        metadata={"discrepancies": job.discrepancy_count, "critical": job.critical_errors},
    )
    db.commit()

    return {
        "id": str(job.id),
        "status": job.status,
        "total_records_processed": job.total_records_processed,
        "matched_records": job.matched_records,
        "unmatched_records": job.unmatched_records,
        "discrepancy_count": job.discrepancy_count,
        "critical_errors": job.critical_errors,
        "manual_review_count": job.manual_review_count,
        "summary": job.summary_json,
    }


@router.get("/results")
def list_reconciliation_results(
    job_id: Optional[UUID] = None,
    employer_group_id: Optional[UUID] = None,
    status_filter: Optional[str] = None,
    severity: Optional[str] = None,
    limit: int = 200,
    ctx: AuthContext = Depends(require_permission("reconciliation:read")),
    db: Session = Depends(get_db),
):
    q = db.query(ReconciliationResult).filter(ReconciliationResult.organization_id == ctx.org_id)
    if job_id:
        q = q.filter(ReconciliationResult.reconciliation_job_id == job_id)
    if employer_group_id:
        q = q.filter(ReconciliationResult.employer_group_id == employer_group_id)
    if status_filter:
        q = q.filter(ReconciliationResult.status == status_filter)
    if severity:
        q = q.filter(ReconciliationResult.severity == severity)

    eg_map = {
        str(eg.id): eg.name
        for eg in db.query(EmployerGroup).filter(EmployerGroup.organization_id == ctx.org_id).all()
    }
    items = q.order_by(ReconciliationResult.created_at.desc()).limit(min(limit, 500)).all()
    return [
        {
            "id": str(r.id),
            "reconciliation_job_id": str(r.reconciliation_job_id),
            "employer_group_id": str(r.employer_group_id),
            "employer_group_name": eg_map.get(str(r.employer_group_id), "Unknown"),
            "discrepancy_type": r.discrepancy_type,
            "severity": r.severity,
            "match_strategy": r.match_strategy,
            "match_confidence": float(r.match_confidence) if r.match_confidence is not None else None,
            "employee_code": r.employee_code,
            "source_a_file": r.source_a_file,
            "source_a_ref": r.source_a_ref,
            "source_b_file": r.source_b_file,
            "source_b_ref": r.source_b_ref,
            "details": r.details,
            "recommended_action": r.recommended_action,
            "diff_payload": r.diff_payload,
            "status": r.status,
            "resolution_notes": r.resolution_notes,
            "created_at": r.created_at,
        }
        for r in items
    ]


@router.patch("/results/{result_id}")
def resolve_reconciliation_result(
    result_id: UUID,
    payload: ResolveDiscrepancyRequest,
    ctx: AuthContext = Depends(require_permission("reconciliation:write")),
    db: Session = Depends(get_db),
):
    if payload.status not in ("open", "manual_review", "resolved", "ignored"):
        raise HTTPException(status_code=400, detail="Invalid status")
    item = (
        db.query(ReconciliationResult)
        .filter(ReconciliationResult.id == result_id, ReconciliationResult.organization_id == ctx.org_id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Reconciliation result not found")
    item.status = payload.status
    item.resolution_notes = payload.resolution_notes
    if payload.status in ("resolved", "ignored"):
        item.resolved_by_id = ctx.user.id
        item.resolved_at = datetime.now(timezone.utc)
    log_audit_event(db, action="reconciliation.result_updated", resource_type="reconciliation_result", organization_id=ctx.org_id, user_id=ctx.user.id, resource_id=str(item.id), metadata={"status": payload.status})
    db.commit()
    return {"id": str(item.id), "status": item.status}
