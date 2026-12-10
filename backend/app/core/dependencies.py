from dataclasses import dataclass
from typing import Callable, Optional
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.permissions import has_permission
from app.core.security import decode_token
from app.database import get_db
from app.models.benefits import Employee, EmployerGroup
from app.models.billing import Subscription
from app.models.organization import Organization, OrganizationMember, User

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AuthContext:
    user: User
    organization: Optional[Organization]
    membership: Optional[OrganizationMember]
    role: str
    is_super_admin: bool
    ip_address: Optional[str] = None

    @property
    def org_id(self) -> UUID:
        if not self.organization:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Organization context required",
            )
        return self.organization.id


def get_current_context(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthContext:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    payload = decode_token(credentials.credentials)
    if not payload or payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject",
        )

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or not found",
        )

    org_id = payload.get("org_id")
    organization = None
    membership = None
    role = "platform_super_admin" if user.is_super_admin else "read_only"

    if org_id:
        organization = db.query(Organization).filter(Organization.id == org_id).first()
        if organization:
            if organization.status == "suspended" and not user.is_super_admin:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Organization account is suspended. Contact support.",
                )
            membership = (
                db.query(OrganizationMember)
                .filter(
                    OrganizationMember.organization_id == organization.id,
                    OrganizationMember.user_id == user.id,
                    OrganizationMember.status == "active",
                )
                .first()
            )
            if membership:
                role = membership.role
            elif not user.is_super_admin:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You do not belong to this organization",
                )

    ip_addr = request.client.host if request.client else None
    return AuthContext(
        user=user,
        organization=organization,
        membership=membership,
        role="platform_super_admin" if user.is_super_admin else role,
        is_super_admin=user.is_super_admin,
        ip_address=ip_addr,
    )


def require_permission(permission: str) -> Callable:
    def _checker(ctx: AuthContext = Depends(get_current_context)) -> AuthContext:
        if not ctx.organization and not ctx.is_super_admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Organization context required",
            )
        if not has_permission(ctx.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions: requires '{permission}'",
            )
        return ctx

    return _checker


def require_super_admin(ctx: AuthContext = Depends(get_current_context)) -> AuthContext:
    if not ctx.is_super_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform Super Admin access required",
        )
    return ctx


def get_org_subscription(db: Session, org_id: UUID) -> Subscription:
    sub = db.query(Subscription).filter(Subscription.organization_id == org_id).first()
    if not sub:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="No active subscription found for organization",
        )
    if sub.status in ("canceled", "unpaid"):
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="Subscription is inactive. Please update billing to continue.",
        )
    return sub


def enforce_employer_limit(db: Session, org_id: UUID) -> None:
    sub = get_org_subscription(db, org_id)
    current_count = (
        db.query(EmployerGroup)
        .filter(EmployerGroup.organization_id == org_id)
        .count()
    )
    if current_count >= sub.max_employer_groups:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=(
                f"Plan limit reached: your {sub.plan_tier.replace('_', ' ').title()} plan allows "
                f"up to {sub.max_employer_groups} employer groups. Upgrade your subscription to add more."
            ),
        )


def enforce_employee_limit(db: Session, org_id: UUID, additional_count: int = 1) -> None:
    sub = get_org_subscription(db, org_id)
    current_count = (
        db.query(Employee)
        .filter(Employee.organization_id == org_id)
        .count()
    )
    if current_count + additional_count > sub.max_employees:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=(
                f"Plan limit reached: your {sub.plan_tier.replace('_', ' ').title()} plan allows "
                f"up to {sub.max_employees:,} employee records (current: {current_count:,}). "
                f"Upgrade your subscription to process more employees."
            ),
        )


def enforce_feature(db: Session, org_id: UUID, feature_key: str) -> None:
    sub = get_org_subscription(db, org_id)
    features = sub.features_json or {}
    if not features.get(feature_key, False):
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=(
                f"The '{feature_key.replace('_', ' ')}' feature is not included in your "
                f"{sub.plan_tier.replace('_', ' ').title()} plan. Please upgrade to unlock it."
            ),
        )
