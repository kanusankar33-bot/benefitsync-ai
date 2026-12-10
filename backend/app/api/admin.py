from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.dependencies import AuthContext, require_super_admin
from app.database import get_db
from app.models.benefits import Employee, EmployerGroup
from app.models.billing import BillingInvoice, Subscription
from app.models.imports import ImportJob
from app.models.operations import AuditLog, FeatureFlag, LeadCapture, ScheduledJob, SupportTicket
from app.models.organization import Organization
from app.services.audit_service import log_audit_event
from app.services.billing_service import PLAN_CATALOG, apply_plan_to_subscription

router = APIRouter(prefix="/admin", tags=["Platform Super Admin"])


class OrgStatusUpdate(BaseModel):
    status: str  # active, suspended


class AdminPlanUpdate(BaseModel):
    plan_tier: str
    status: str = "active"


class FeatureFlagUpdate(BaseModel):
    is_enabled: bool
    rollout_percentage: Optional[int] = None


class TicketReplyRequest(BaseModel):
    status: str
    admin_response: str


@router.get("/overview")
def get_admin_overview(
    ctx: AuthContext = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    orgs = db.query(Organization).all()
    subs = db.query(Subscription).all()

    active_subs = [s for s in subs if s.status == "active"]
    trial_subs = [s for s in subs if s.status == "trialing"]
    canceled_subs = [s for s in subs if s.status == "canceled"]
    past_due_subs = [s for s in subs if s.status == "past_due"]

    mrr_cents = sum(s.monthly_price_cents for s in active_subs)
    mrr = round(mrr_cents / 100.0, 2)
    arr = round(mrr * 12, 2)
    arpa = round(mrr / len(active_subs), 2) if active_subs else 0.0
    total_ever_paid_or_canceled = len(active_subs) + len(canceled_subs)
    churn_rate = round((len(canceled_subs) / total_ever_paid_or_canceled) * 100, 1) if total_ever_paid_or_canceled else 0.0
    conversion_denom = len(active_subs) + len(trial_subs)
    conversion_rate = round((len(active_subs) / conversion_denom) * 100, 1) if conversion_denom else 0.0

    failed_payments = db.query(BillingInvoice).filter(BillingInvoice.status == "failed").count() + len(past_due_subs)
    failed_imports = db.query(ImportJob).filter(ImportJob.status == "failed").count()
    failed_jobs = db.query(ScheduledJob).filter(ScheduledJob.status == "failed").count()
    open_tickets = db.query(SupportTicket).filter(SupportTicket.status.in_(["open", "escalated"])).count()
    total_leads = db.query(LeadCapture).count()

    # Strictly aggregated counts — never expose employee-level PII
    total_employer_groups = db.query(EmployerGroup).count()
    total_employees_aggregated = db.query(Employee).count()

    return {
        "revenue": {
            "mrr_usd": mrr,
            "arr_usd": arr,
            "arpa_usd": arpa,
            "active_subscribers": len(active_subs),
            "trial_accounts": len(trial_subs),
            "canceled_accounts": len(canceled_subs),
            "churn_rate_pct": churn_rate,
            "conversion_rate_pct": conversion_rate,
            "failed_payments": failed_payments,
            "mrr_target_usd": 10000.0,
        },
        "platform": {
            "total_organizations": len(orgs),
            "total_employer_groups": total_employer_groups,
            "total_employees_aggregated": total_employees_aggregated,
            "failed_imports": failed_imports,
            "failed_background_jobs": failed_jobs,
            "open_support_tickets": open_tickets,
            "marketing_leads": total_leads,
            "system_health": "healthy" if failed_jobs == 0 else "degraded",
        },
    }


@router.get("/organizations")
def list_all_organizations(
    ctx: AuthContext = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    orgs = db.query(Organization).order_by(Organization.created_at.desc()).all()
    results = []
    for o in orgs:
        sub = o.subscription
        eg_count = db.query(EmployerGroup).filter(EmployerGroup.organization_id == o.id).count()
        emp_count = db.query(Employee).filter(Employee.organization_id == o.id).count()
        results.append({
            "id": str(o.id),
            "name": o.name,
            "slug": o.slug,
            "status": o.status,
            "contact_email": o.contact_email,
            "plan_tier": sub.plan_tier if sub else "none",
            "subscription_status": sub.status if sub else "none",
            "mrr_usd": (sub.monthly_price_cents / 100.0) if (sub and sub.status == "active") else 0.0,
            "employer_groups_count": eg_count,
            "employees_count": emp_count,
            "created_at": o.created_at,
        })
    return results


@router.patch("/organizations/{org_id}/status")
def update_organization_status(
    org_id: UUID,
    payload: OrgStatusUpdate,
    ctx: AuthContext = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    if payload.status not in ("active", "suspended"):
        raise HTTPException(status_code=400, detail="Status must be 'active' or 'suspended'")
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    org.status = payload.status
    log_audit_event(db, action="admin.org_status_changed", resource_type="organization", organization_id=org.id, user_id=ctx.user.id, metadata={"status": payload.status})
    db.commit()
    return {"id": str(org.id), "status": org.status}


@router.patch("/organizations/{org_id}/plan")
def admin_update_org_plan(
    org_id: UUID,
    payload: AdminPlanUpdate,
    ctx: AuthContext = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    if payload.plan_tier not in PLAN_CATALOG:
        raise HTTPException(status_code=400, detail="Invalid plan tier")
    sub = db.query(Subscription).filter(Subscription.organization_id == org_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found")
    apply_plan_to_subscription(db, sub, payload.plan_tier, sub.billing_interval, status=payload.status, create_invoice=False)
    log_audit_event(db, action="admin.plan_updated", resource_type="subscription", organization_id=org_id, user_id=ctx.user.id, metadata={"plan_tier": payload.plan_tier})
    db.commit()
    return {"organization_id": str(org_id), "plan_tier": sub.plan_tier, "status": sub.status}


@router.get("/feature-flags")
def list_feature_flags(ctx: AuthContext = Depends(require_super_admin), db: Session = Depends(get_db)):
    flags = db.query(FeatureFlag).order_by(FeatureFlag.key).all()
    return [
        {
            "id": str(f.id),
            "key": f.key,
            "name": f.name,
            "description": f.description,
            "is_enabled": f.is_enabled,
            "rollout_percentage": f.rollout_percentage,
        }
        for f in flags
    ]


@router.patch("/feature-flags/{flag_key}")
def update_feature_flag(
    flag_key: str,
    payload: FeatureFlagUpdate,
    ctx: AuthContext = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    flag = db.query(FeatureFlag).filter(FeatureFlag.key == flag_key).first()
    if not flag:
        raise HTTPException(status_code=404, detail="Feature flag not found")
    flag.is_enabled = payload.is_enabled
    if payload.rollout_percentage is not None:
        flag.rollout_percentage = payload.rollout_percentage
    db.commit()
    return {"key": flag.key, "is_enabled": flag.is_enabled}


@router.get("/support-tickets")
def list_all_tickets(ctx: AuthContext = Depends(require_super_admin), db: Session = Depends(get_db)):
    items = db.query(SupportTicket).order_by(SupportTicket.created_at.desc()).limit(100).all()
    return [
        {
            "id": str(t.id),
            "organization_id": str(t.organization_id) if t.organization_id else None,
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


@router.patch("/support-tickets/{ticket_id}")
def reply_support_ticket(
    ticket_id: UUID,
    payload: TicketReplyRequest,
    ctx: AuthContext = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    t = db.query(SupportTicket).filter(SupportTicket.id == ticket_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Ticket not found")
    t.status = payload.status
    t.admin_response = payload.admin_response
    db.commit()
    return {"id": str(t.id), "status": t.status}


@router.get("/security-events")
def list_security_events(ctx: AuthContext = Depends(require_super_admin), db: Session = Depends(get_db)):
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.action.in_(["auth.login_failed", "auth.mfa_enabled", "auth.mfa_disabled", "admin.org_status_changed", "auth.register"]))
        .order_by(AuditLog.created_at.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "id": str(a.id),
            "action": a.action,
            "status": a.status,
            "ip_address": a.ip_address,
            "metadata": a.metadata_json,
            "created_at": a.created_at,
        }
        for a in logs
    ]
