from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
from uuid import UUID

import stripe
from sqlalchemy.orm import Session

from app.config import settings
from app.models.benefits import Employee, EmployerGroup
from app.models.billing import BillingInvoice, Subscription, SubscriptionUsage

PLAN_CATALOG: Dict[str, Dict[str, Any]] = {
    "starter": {
        "tier": "starter",
        "name": "Starter",
        "monthly_price_cents": 9900,
        "annual_price_cents": 99000,  # 2 months free
        "max_employer_groups": 5,
        "max_employees": 1000,
        "description": "For small independent agencies starting to automate census validation.",
        "features": {
            "basic_validation": True,
            "standard_reports": True,
            "advanced_validation": False,
            "automated_reconciliation": False,
            "custom_validation_rules": False,
            "sftp_integration": False,
            "multi_user": True,
            "expanded_audit_history": False,
            "priority_support": False,
        },
        "highlights": [
            "Up to 5 employer groups",
            "Up to 1,000 employee records",
            "Deterministic census & enrollment validation",
            "Standard CSV & Excel exports",
            "14-day free trial",
        ],
    },
    "professional": {
        "tier": "professional",
        "name": "Professional",
        "monthly_price_cents": 19900,
        "annual_price_cents": 199000,
        "max_employer_groups": 25,
        "max_employees": 5000,
        "description": "For growing benefits agencies managing multi-group reconciliations.",
        "features": {
            "basic_validation": True,
            "standard_reports": True,
            "advanced_validation": True,
            "automated_reconciliation": True,
            "custom_validation_rules": False,
            "sftp_integration": True,
            "multi_user": True,
            "expanded_audit_history": False,
            "priority_support": False,
        },
        "highlights": [
            "Up to 25 employer groups",
            "Up to 5,000 employee records",
            "Advanced cross-file reconciliation engine",
            "SFTP & data connector automation",
            "Historical reports & PDF exports",
            "Unlimited team members with RBAC",
        ],
    },
    "agency_plus": {
        "tier": "agency_plus",
        "name": "Agency Plus",
        "monthly_price_cents": 39900,
        "annual_price_cents": 399000,
        "max_employer_groups": 75,
        "max_employees": 15000,
        "description": "For large agencies and TPAs requiring custom rules and full audit compliance.",
        "features": {
            "basic_validation": True,
            "standard_reports": True,
            "advanced_validation": True,
            "automated_reconciliation": True,
            "custom_validation_rules": True,
            "sftp_integration": True,
            "multi_user": True,
            "expanded_audit_history": True,
            "priority_support": True,
        },
        "highlights": [
            "Up to 75 employer groups",
            "Up to 15,000 employee records",
            "Custom validation rule builder",
            "Expanded audit history & retention controls",
            "Priority support & dedicated escalation",
            "Full AI Assistant & Connector Hub",
        ],
    },
}


def create_default_subscription(
    db: Session,
    organization_id: UUID,
    plan_tier: str = "professional",
    trial_days: int = 14,
) -> Subscription:
    plan = PLAN_CATALOG.get(plan_tier, PLAN_CATALOG["starter"])
    now = datetime.now(timezone.utc)
    sub = Subscription(
        organization_id=organization_id,
        plan_tier=plan["tier"],
        billing_interval="monthly",
        status="trialing",
        monthly_price_cents=plan["monthly_price_cents"],
        trial_ends_at=now + timedelta(days=trial_days),
        current_period_start=now,
        current_period_end=now + timedelta(days=trial_days),
        max_employer_groups=plan["max_employer_groups"],
        max_employees=plan["max_employees"],
        features_json=plan["features"],
    )
    db.add(sub)
    db.flush()
    return sub


def apply_plan_to_subscription(
    db: Session,
    sub: Subscription,
    plan_tier: str,
    billing_interval: str = "monthly",
    status: str = "active",
    create_invoice: bool = True,
) -> Subscription:
    plan = PLAN_CATALOG.get(plan_tier)
    if not plan:
        raise ValueError(f"Unknown plan tier: {plan_tier}")

    now = datetime.now(timezone.utc)
    period_days = 365 if billing_interval == "annual" else 30
    amount = plan["annual_price_cents"] if billing_interval == "annual" else plan["monthly_price_cents"]

    sub.plan_tier = plan["tier"]
    sub.billing_interval = billing_interval
    sub.status = status
    sub.monthly_price_cents = plan["monthly_price_cents"]
    sub.max_employer_groups = plan["max_employer_groups"]
    sub.max_employees = plan["max_employees"]
    sub.features_json = plan["features"]
    sub.cancel_at_period_end = False
    sub.current_period_start = now
    sub.current_period_end = now + timedelta(days=period_days)

    if create_invoice and status == "active":
        inv_count = db.query(BillingInvoice).filter(BillingInvoice.organization_id == sub.organization_id).count()
        inv = BillingInvoice(
            organization_id=sub.organization_id,
            invoice_number=f"BS-{now.strftime('%Y%m')}-{inv_count + 1:04d}",
            amount_cents=amount,
            currency="usd",
            status="paid",
            plan_tier=plan["tier"],
            period_start=now,
            period_end=now + timedelta(days=period_days),
        )
        db.add(inv)
    db.flush()
    return sub


def refresh_subscription_usage(db: Session, organization_id: UUID) -> SubscriptionUsage:
    period_month = datetime.now(timezone.utc).strftime("%Y-%m")
    usage = (
        db.query(SubscriptionUsage)
        .filter(
            SubscriptionUsage.organization_id == organization_id,
            SubscriptionUsage.period_month == period_month,
        )
        .first()
    )
    if not usage:
        usage = SubscriptionUsage(
            organization_id=organization_id,
            period_month=period_month,
        )
        db.add(usage)

    usage.employer_groups_count = (
        db.query(EmployerGroup).filter(EmployerGroup.organization_id == organization_id).count()
    )
    usage.employees_count = (
        db.query(Employee).filter(Employee.organization_id == organization_id).count()
    )
    db.flush()
    return usage


def create_stripe_checkout_session(
    sub: Subscription,
    plan_tier: str,
    billing_interval: str,
    customer_email: str,
) -> Dict[str, Any]:
    """Create a real Stripe Checkout session if Stripe keys are configured, or return test-mode simulation details."""
    price_map = {
        ("starter", "monthly"): settings.STRIPE_PRICE_STARTER_MONTHLY,
        ("starter", "annual"): settings.STRIPE_PRICE_STARTER_ANNUAL,
        ("professional", "monthly"): settings.STRIPE_PRICE_PRO_MONTHLY,
        ("professional", "annual"): settings.STRIPE_PRICE_PRO_ANNUAL,
        ("agency_plus", "monthly"): settings.STRIPE_PRICE_AGENCY_MONTHLY,
        ("agency_plus", "annual"): settings.STRIPE_PRICE_AGENCY_ANNUAL,
    }
    price_id = price_map.get((plan_tier, billing_interval))

    if settings.STRIPE_SECRET_KEY and price_id:
        stripe.api_key = settings.STRIPE_SECRET_KEY
        session = stripe.checkout.Session.create(
            mode="subscription",
            customer_email=customer_email,
            line_items=[{"price": price_id, "quantity": 1}],
            success_url=f"{settings.FRONTEND_URL}/app/billing?checkout=success&plan={plan_tier}",
            cancel_url=f"{settings.FRONTEND_URL}/app/billing?checkout=canceled",
            metadata={
                "organization_id": str(sub.organization_id),
                "plan_tier": plan_tier,
                "billing_interval": billing_interval,
            },
        )
        return {
            "mode": "stripe_live_or_test",
            "checkout_url": session.url,
            "session_id": session.id,
        }

    return {
        "mode": "local_test_mode",
        "checkout_url": f"{settings.FRONTEND_URL}/app/billing?checkout=simulated&plan={plan_tier}&interval={billing_interval}",
        "session_id": f"cs_test_sim_{plan_tier}_{billing_interval}",
        "note": "Stripe API keys not configured. Plan can be activated directly in test mode.",
    }


def create_stripe_portal_session(sub: Subscription) -> Dict[str, Any]:
    if settings.STRIPE_SECRET_KEY and sub.stripe_customer_id:
        stripe.api_key = settings.STRIPE_SECRET_KEY
        portal = stripe.billing_portal.Session.create(
            customer=sub.stripe_customer_id,
            return_url=f"{settings.FRONTEND_URL}/app/billing",
        )
        return {"mode": "stripe", "portal_url": portal.url}
    return {
        "mode": "local_test_mode",
        "portal_url": f"{settings.FRONTEND_URL}/app/billing?portal=local",
        "note": "Stripe customer portal requires STRIPE_SECRET_KEY and a synced Stripe customer.",
    }
