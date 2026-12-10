from datetime import datetime, timezone
from typing import Any, Dict, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.dependencies import AuthContext, enforce_feature, get_current_context, require_permission
from app.core.security import encrypt_value
from app.database import get_db
from app.models.benefits import EmployerGroup
from app.models.operations import AuditLog, DataConnector, Notification, ScheduledJob, SFTPConnection, SupportTicket
from app.services.audit_service import log_audit_event
from app.services.reconciliation_engine import run_reconciliation
from app.services.sftp_service import create_notification, test_sftp_connection

router = APIRouter(prefix="/automation", tags=["Automation, SFTP & Connectors"])


class SFTPCreate(BaseModel):
    name: str
    employer_group_id: Optional[UUID] = None
    host: str
    port: int = 22
    username: str
    password: Optional[str] = None
    private_key: Optional[str] = None
    remote_directory: str = "/"
    file_pattern: str = "*.csv"
    report_type: str = "employee_census"


class ConnectorCreate(BaseModel):
    name: str
    employer_group_id: Optional[UUID] = None
    connector_type: str  # sftp, payroll, hris, carrier, enrollment_platform
    provider: str  # adp, gusto, workday, employee_navigator, ease, bswift, bcbs, uhc, custom_sftp
    direction: str = "inbound"
    config_json: Dict[str, Any] = {}
    credentials_secret: Optional[str] = None


class ScheduledJobCreate(BaseModel):
    name: str
    employer_group_id: Optional[UUID] = None
    job_type: str  # sftp_import, validation_sweep, reconciliation_run, weekly_digest
    cron_schedule: str = "0 6 * * 1"
    config_json: Dict[str, Any] = {}


class SupportTicketCreate(BaseModel):
    subject: str
    category: str = "general"  # billing, security, data_loss, technical, general
    priority: str = "medium"
    description: str


# --- SFTP Connections (Encrypted credentials, never displayed again) ---

@router.get("/sftp")
def list_sftp_connections(
    ctx: AuthContext = Depends(require_permission("automation:read")),
    db: Session = Depends(get_db),
):
    conns = db.query(SFTPConnection).filter(SFTPConnection.organization_id == ctx.org_id).order_by(SFTPConnection.created_at.desc()).all()
    return [
        {
            "id": str(c.id),
            "name": c.name,
            "employer_group_id": str(c.employer_group_id) if c.employer_group_id else None,
            "host": c.host,
            "port": c.port,
            "username": c.username,
            "has_password": bool(c.password_encrypted),
            "has_private_key": bool(c.private_key_encrypted),
            "remote_directory": c.remote_directory,
            "file_pattern": c.file_pattern,
            "report_type": c.report_type,
            "is_active": c.is_active,
            "last_tested_at": c.last_tested_at,
            "last_test_status": c.last_test_status,
            "last_sync_at": c.last_sync_at,
        }
        for c in conns
    ]


@router.post("/sftp", status_code=status.HTTP_201_CREATED)
def create_sftp_connection(
    payload: SFTPCreate,
    ctx: AuthContext = Depends(require_permission("automation:write")),
    db: Session = Depends(get_db),
):
    enforce_feature(db, ctx.org_id, "sftp_integration")
    conn = SFTPConnection(
        organization_id=ctx.org_id,
        employer_group_id=payload.employer_group_id,
        name=payload.name.strip(),
        host=payload.host.strip(),
        port=payload.port,
        username=payload.username.strip(),
        password_encrypted=encrypt_value(payload.password) if payload.password else None,
        private_key_encrypted=encrypt_value(payload.private_key) if payload.private_key else None,
        remote_directory=payload.remote_directory,
        file_pattern=payload.file_pattern,
        report_type=payload.report_type,
    )
    db.add(conn)
    log_audit_event(db, action="sftp.created", resource_type="sftp_connection", organization_id=ctx.org_id, user_id=ctx.user.id, metadata={"host": payload.host})
    db.commit()
    return {"id": str(conn.id), "name": conn.name, "host": conn.host, "has_password": bool(conn.password_encrypted)}


@router.post("/sftp/{conn_id}/test")
def run_sftp_test(
    conn_id: UUID,
    ctx: AuthContext = Depends(require_permission("automation:write")),
    db: Session = Depends(get_db),
):
    conn = db.query(SFTPConnection).filter(SFTPConnection.id == conn_id, SFTPConnection.organization_id == ctx.org_id).first()
    if not conn:
        raise HTTPException(status_code=404, detail="SFTP connection not found")
    result = test_sftp_connection(conn)
    db.commit()
    return result


# --- Strategic Data Integration Layer (Connectors Hub) ---

@router.get("/connectors")
def list_connectors(
    ctx: AuthContext = Depends(require_permission("automation:read")),
    db: Session = Depends(get_db),
):
    items = db.query(DataConnector).filter(DataConnector.organization_id == ctx.org_id).order_by(DataConnector.created_at.desc()).all()
    return [
        {
            "id": str(c.id),
            "name": c.name,
            "employer_group_id": str(c.employer_group_id) if c.employer_group_id else None,
            "connector_type": c.connector_type,
            "provider": c.provider,
            "direction": c.direction,
            "config_json": c.config_json,
            "has_credentials": bool(c.credentials_encrypted),
            "status": c.status,
            "last_sync_at": c.last_sync_at,
            "last_sync_summary": c.last_sync_summary,
        }
        for c in items
    ]


@router.post("/connectors", status_code=status.HTTP_201_CREATED)
def create_connector(
    payload: ConnectorCreate,
    ctx: AuthContext = Depends(require_permission("automation:write")),
    db: Session = Depends(get_db),
):
    conn = DataConnector(
        organization_id=ctx.org_id,
        employer_group_id=payload.employer_group_id,
        name=payload.name.strip(),
        connector_type=payload.connector_type,
        provider=payload.provider,
        direction=payload.direction,
        config_json=payload.config_json,
        credentials_encrypted=encrypt_value(payload.credentials_secret) if payload.credentials_secret else None,
        status="configured",
    )
    db.add(conn)
    log_audit_event(db, action="connector.created", resource_type="data_connector", organization_id=ctx.org_id, user_id=ctx.user.id, metadata={"provider": payload.provider, "type": payload.connector_type})
    db.commit()
    return {"id": str(conn.id), "name": conn.name, "provider": conn.provider, "status": conn.status}


# --- Scheduled Automation Jobs ---

@router.get("/jobs")
def list_scheduled_jobs(
    ctx: AuthContext = Depends(require_permission("automation:read")),
    db: Session = Depends(get_db),
):
    jobs = db.query(ScheduledJob).filter(ScheduledJob.organization_id == ctx.org_id).order_by(ScheduledJob.created_at.desc()).all()
    return [
        {
            "id": str(j.id),
            "name": j.name,
            "employer_group_id": str(j.employer_group_id) if j.employer_group_id else None,
            "job_type": j.job_type,
            "cron_schedule": j.cron_schedule,
            "is_enabled": j.is_enabled,
            "status": j.status,
            "retry_count": j.retry_count,
            "last_run_at": j.last_run_at,
            "last_error": j.last_error,
        }
        for j in jobs
    ]


@router.post("/jobs", status_code=status.HTTP_201_CREATED)
def create_scheduled_job(
    payload: ScheduledJobCreate,
    ctx: AuthContext = Depends(require_permission("automation:write")),
    db: Session = Depends(get_db),
):
    job = ScheduledJob(
        organization_id=ctx.org_id,
        employer_group_id=payload.employer_group_id,
        name=payload.name.strip(),
        job_type=payload.job_type,
        cron_schedule=payload.cron_schedule,
        config_json=payload.config_json,
        is_enabled=True,
        status="idle",
    )
    db.add(job)
    log_audit_event(db, action="scheduler.job_created", resource_type="scheduled_job", organization_id=ctx.org_id, user_id=ctx.user.id, metadata={"job_type": payload.job_type})
    db.commit()
    return {"id": str(job.id), "name": job.name, "status": job.status}


@router.post("/jobs/{job_id}/run")
def execute_scheduled_job_now(
    job_id: UUID,
    ctx: AuthContext = Depends(require_permission("automation:write")),
    db: Session = Depends(get_db),
):
    job = db.query(ScheduledJob).filter(ScheduledJob.id == job_id, ScheduledJob.organization_id == ctx.org_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Scheduled job not found")

    job.last_run_at = datetime.now(timezone.utc)
    try:
        if job.job_type == "reconciliation_run" and job.employer_group_id:
            eg = db.query(EmployerGroup).filter(EmployerGroup.id == job.employer_group_id, EmployerGroup.organization_id == ctx.org_id).first()
            if eg:
                run_reconciliation(db, ctx.org_id, eg, ctx.user.id, f"Scheduled: {job.name}")
        job.status = "completed"
        job.last_error = None
        create_notification(
            db,
            organization_id=ctx.org_id,
            category="system",
            title=f"Scheduled job completed: {job.name}",
            message=f"Automation job '{job.name}' ({job.job_type}) finished successfully.",
        )
    except Exception as exc:
        job.status = "failed"
        job.retry_count += 1
        job.last_error = str(exc)[:300]
        create_notification(
            db,
            organization_id=ctx.org_id,
            category="critical_error",
            severity="warning",
            title=f"Scheduled job failed: {job.name}",
            message=f"Job '{job.name}' failed (attempt {job.retry_count}/{job.max_retries}): {job.last_error}",
        )
    db.commit()
    return {"id": str(job.id), "status": job.status, "last_error": job.last_error}


# --- Notifications & Audit Logs ---

@router.get("/notifications")
def list_notifications(
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    items = (
        db.query(Notification)
        .filter(Notification.organization_id == ctx.org_id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": str(n.id),
            "category": n.category,
            "severity": n.severity,
            "title": n.title,
            "message": n.message,
            "is_read": n.is_read,
            "created_at": n.created_at,
        }
        for n in items
    ]


@router.patch("/notifications/{notif_id}/read")
def mark_notification_read(
    notif_id: UUID,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    n = db.query(Notification).filter(Notification.id == notif_id, Notification.organization_id == ctx.org_id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found")
    n.is_read = True
    db.commit()
    return {"id": str(n.id), "is_read": True}


@router.get("/audit-logs")
def list_audit_logs(
    ctx: AuthContext = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
):
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.organization_id == ctx.org_id)
        .order_by(AuditLog.created_at.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "id": str(a.id),
            "action": a.action,
            "resource_type": a.resource_type,
            "resource_id": a.resource_id,
            "status": a.status,
            "ip_address": a.ip_address,
            "metadata": a.metadata_json,
            "created_at": a.created_at,
        }
        for a in logs
    ]


# --- Support Tickets with Automatic Human Escalation ---

@router.get("/support-tickets")
def list_org_tickets(
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    items = (
        db.query(SupportTicket)
        .filter(SupportTicket.organization_id == ctx.org_id)
        .order_by(SupportTicket.created_at.desc())
        .all()
    )
    return [
        {
            "id": str(t.id),
            "subject": t.subject,
            "category": t.category,
            "priority": t.priority,
            "status": t.status,
            "requires_human_escalation": t.requires_human_escalation,
            "description": t.description,
            "admin_response": t.admin_response,
            "created_at": t.created_at,
        }
        for t in items
    ]


@router.post("/support-tickets", status_code=status.HTTP_201_CREATED)
def create_support_ticket(
    payload: SupportTicketCreate,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    escalate = payload.category in ("billing", "security", "data_loss")
    ticket = SupportTicket(
        organization_id=ctx.org_id,
        user_id=ctx.user.id,
        subject=payload.subject.strip(),
        category=payload.category,
        priority="high" if escalate else payload.priority,
        status="escalated" if escalate else "open",
        requires_human_escalation=escalate,
        description=payload.description.strip(),
    )
    db.add(ticket)
    db.commit()
    return {
        "id": str(ticket.id),
        "status": ticket.status,
        "requires_human_escalation": ticket.requires_human_escalation,
    }
