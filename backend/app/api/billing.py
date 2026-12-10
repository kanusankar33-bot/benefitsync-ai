import json
from typing import Optional
from uuid import UUID

import stripe
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import settings
from app.core.dependencies import AuthContext, get_current_context, require_permission
from app.database import get_db
from app.models.billing import BillingInvoice, Subscription
from app.services.audit_service import log_audit_event
from app.services.billing_service import (
    PLAN_CATALOG,
    apply_plan_to_subscription,
    create_stripe_checkout_session,
    create_stripe_portal_session,
    refresh_subscription_usage,
)
from app.services.sftp_service import create_notification

router = APIRouter(prefix="/billing", tags=["Subscription & Billing"])


class CheckoutRequest(BaseModel):
    plan_tier: str  # starter, professional, agency_plus
    billing_interval: str = "monthly"  # monthly, annual


class SimulateWebhookRequest(BaseModel):
    event_type: str  # checkout.session.completed, invoice.payment_failed, customer.subscription.deleted
    plan_tier: Optional[str] = "professional"
    billing_interval: Optional[str] = "monthly"


@router.get("/plans")
def list_plans():
    return list(PLAN_CATALOG.values())


@router.get("/summary")
def get_billing_summary(
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    sub = db.query(Subscription).filter(Subscription.organization_id == ctx.org_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found")
    usage = refresh_subscription_usage(db, ctx.org_id)
    invoices = (
        db.query(BillingInvoice)
        .filter(BillingInvoice.organization_id == ctx.org_id)
        .order_by(BillingInvoice.created_at.desc())
        .limit(24)
        .all()
    )
    db.commit()
    return {
        "subscription": {
            "id": str(sub.id),
            "plan_tier": sub.plan_tier,
            "plan_name": PLAN_CATALOG.get(sub.plan_tier, {}).get("name", sub.plan_tier),
            "billing_interval": sub.billing_interval,
            "status": sub.status,
            "monthly_price_usd": sub.monthly_price_cents / 100.0,
            "max_employer_groups": sub.max_employer_groups,
            "max_employees": sub.max_employees,
            "features": sub.features_json or {},
            "trial_ends_at": sub.trial_ends_at,
            "current_period_start": sub.current_period_start,
            "current_period_end": sub.current_period_end,
            "cancel_at_period_end": sub.cancel_at_period_end,
        },
        "usage": {
            "period_month": usage.period_month,
            "employer_groups_count": usage.employer_groups_count,
            "employer_groups_limit": sub.max_employer_groups,
            "employees_count": usage.employees_count,
            "employees_limit": sub.max_employees,
        },
        "invoices": [
            {
                "id": str(inv.id),
                "invoice_number": inv.invoice_number,
                "amount_usd": inv.amount_cents / 100.0,
                "currency": inv.currency,
                "status": inv.status,
                "plan_tier": inv.plan_tier,
                "created_at": inv.created_at,
            }
            for inv in invoices
        ],
        "plans": list(PLAN_CATALOG.values()),
    }


@router.post("/checkout")
def start_checkout(
    payload: CheckoutRequest,
    ctx: AuthContext = Depends(require_permission("billing:manage")),
    db: Session = Depends(get_db),
):
    if payload.plan_tier not in PLAN_CATALOG:
        raise HTTPException(status_code=400, detail="Invalid plan tier")
    if payload.billing_interval not in ("monthly", "annual"):
        raise HTTPException(status_code=400, detail="Invalid billing interval")

    sub = db.query(Subscription).filter(Subscription.organization_id == ctx.org_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found")

    session_info = create_stripe_checkout_session(
        sub=sub,
        plan_tier=payload.plan_tier,
        billing_interval=payload.billing_interval,
        customer_email=ctx.user.email,
    )
    # In local test mode (when Stripe keys are not set), immediately apply the upgrade so test flows work end-to-end
    if session_info["mode"] == "local_test_mode":
        apply_plan_to_subscription(db, sub, payload.plan_tier, payload.billing_interval, status="active")
        create_notification(
            db,
            organization_id=ctx.org_id,
            category="billing",
            title=f"Subscription updated to {PLAN_CATALOG[payload.plan_tier]['name']}",
            message=f"Your plan is now active on {payload.billing_interval} billing.",
        )
        log_audit_event(
            db,
            action="billing.plan_changed",
            resource_type="subscription",
            organization_id=ctx.org_id,
            user_id=ctx.user.id,
            metadata={"plan_tier": payload.plan_tier, "interval": payload.billing_interval},
        )
        db.commit()
    return session_info


@router.post("/portal")
def open_customer_portal(
    ctx: AuthContext = Depends(require_permission("billing:manage")),
    db: Session = Depends(get_db),
):
    sub = db.query(Subscription).filter(Subscription.organization_id == ctx.org_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found")
    return create_stripe_portal_session(sub)


@router.post("/cancel")
def cancel_subscription(
    ctx: AuthContext = Depends(require_permission("billing:manage")),
    db: Session = Depends(get_db),
):
    sub = db.query(Subscription).filter(Subscription.organization_id == ctx.org_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found")
    sub.cancel_at_period_end = True
    log_audit_event(db, action="billing.cancel_scheduled", resource_type="subscription", organization_id=ctx.org_id, user_id=ctx.user.id)
    db.commit()
    return {"message": "Subscription scheduled for cancellation at end of current billing period."}


@router.post("/webhook")
async def stripe_webhook(
    request: Request,
    stripe_signature: Optional[str] = Header(default=None, alias="Stripe-Signature"),
    db: Session = Depends(get_db),
):
    raw_body = await request.body()
    if settings.STRIPE_WEBHOOK_SECRET:
        if not stripe_signature:
            raise HTTPException(status_code=400, detail="Missing Stripe-Signature header")
        try:
            event = stripe.Webhook.construct_event(
                payload=raw_body,
                sig_header=stripe_signature,
                secret=settings.STRIPE_WEBHOOK_SECRET,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid Stripe webhook signature: {exc}")
    else:
        try:
            event = json.loads(raw_body.decode("utf-8"))
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON payload")

    event_type = event.get("type")
    data_obj = (event.get("data") or {}).get("object") or {}
    meta = data_obj.get("metadata") or {}
    org_id_str = meta.get("organization_id")

    sub = None
    if org_id_str:
        sub = db.query(Subscription).filter(Subscription.organization_id == UUID(org_id_str)).first()
    elif data_obj.get("customer"):
        sub = db.query(Subscription).filter(Subscription.stripe_customer_id == data_obj["customer"]).first()

    if sub:
        if event_type == "checkout.session.completed":
            tier = meta.get("plan_tier", "professional")
            interval = meta.get("billing_interval", "monthly")
            sub.stripe_customer_id = data_obj.get("customer") or sub.stripe_customer_id
            sub.stripe_subscription_id = data_obj.get("subscription") or sub.stripe_subscription_id
            apply_plan_to_subscription(db, sub, tier, interval, status="active")
        elif event_type == "invoice.payment_failed":
            sub.status = "past_due"
            create_notification(
                db,
                organization_id=sub.organization_id,
                category="billing",
                severity="critical",
                title="Payment failed",
                message="Your latest subscription payment failed. Please update your payment method.",
            )
        elif event_type == "customer.subscription.deleted":
            sub.status = "canceled"
        elif event_type == "customer.subscription.updated":
            new_status = data_obj.get("status")
            if new_status:
                sub.status = new_status
        log_audit_event(db, action=f"stripe.{event_type}", resource_type="subscription", organization_id=sub.organization_id, metadata={"status": sub.status})
        db.commit()

    return {"received": True, "event_type": event_type}
