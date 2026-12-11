import re
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.core.dependencies import AuthContext, get_current_context
from app.core.permissions import ROLE_AGENCY_OWNER
from app.core.rate_limit import rate_limit_auth
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    decrypt_value,
    encrypt_value,
    generate_mfa_secret,
    generate_secure_token,
    get_mfa_provisioning_uri,
    hash_password,
    verify_mfa_code,
    verify_password,
)
from app.database import get_db
from app.models.organization import Organization, OrganizationMember, User
from app.services.audit_service import log_audit_event
from app.services.billing_service import create_default_subscription
from app.services.email_service import send_password_reset_email, send_verification_email
from app.services.sftp_service import create_notification

router = APIRouter(prefix="/auth", tags=["Authentication"])


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    organization_name: str = Field(min_length=2, max_length=200)
    plan_tier: str = Field(default="professional")


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    mfa_code: Optional[str] = None


class RefreshRequest(BaseModel):
    refresh_token: str


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class ProfileUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    job_title: Optional[str] = None
    phone: Optional[str] = None


class MFAVerifyRequest(BaseModel):
    code: str


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "agency"
    return f"{base}-{generate_secure_token(3).lower()}"


def _serialize_auth_response(user: User, org: Optional[Organization], role: str):
    access = create_access_token(
        subject=str(user.id),
        org_id=str(org.id) if org else None,
        role=role,
        is_super_admin=user.is_super_admin,
    )
    refresh = create_refresh_token(subject=str(user.id), org_id=str(org.id) if org else None)
    return {
        "access_token": access,
        "refresh_token": refresh,
        "token_type": "bearer",
        "user": {
            "id": str(user.id),
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "job_title": user.job_title,
            "phone": user.phone,
            "is_email_verified": user.is_email_verified,
            "is_super_admin": user.is_super_admin,
            "mfa_enabled": user.mfa_enabled,
            "role": role,
        },
        "organization": {
            "id": str(org.id),
            "name": org.name,
            "slug": org.slug,
            "status": org.status,
            "ai_enabled": org.ai_enabled,
            "onboarding_completed": org.onboarding_completed,
        }
        if org
        else None,
    }


@router.post("/register", status_code=status.HTTP_201_CREATED, dependencies=[Depends(rate_limit_auth)])
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    email_norm = payload.email.lower().strip()
    if db.query(User).filter(User.email == email_norm).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists")

    verify_token = generate_secure_token(24)
    user = User(
        email=email_norm,
        password_hash=hash_password(payload.password),
        first_name=payload.first_name.strip(),
        last_name=payload.last_name.strip(),
        is_email_verified=False,
        email_verification_token=verify_token,
    )
    db.add(user)
    db.flush()

    org = Organization(
        name=payload.organization_name.strip(),
        slug=_slugify(payload.organization_name),
        status="active",
        contact_email=email_norm,
        ai_enabled=True,
        onboarding_completed=False,
    )
    db.add(org)
    db.flush()

    membership = OrganizationMember(
        organization_id=org.id,
        user_id=user.id,
        role=ROLE_AGENCY_OWNER,
        status="active",
    )
    db.add(membership)

    tier = payload.plan_tier if payload.plan_tier in ("starter", "professional", "agency_plus") else "professional"
    create_default_subscription(db, org.id, plan_tier=tier, trial_days=14)
    create_notification(
        db,
        organization_id=org.id,
        user_id=user.id,
        category="system",
        title="Welcome to BenefitSync AI",
        message="Your 14-day free trial is active. Complete onboarding to upload your first census file.",
    )
    log_audit_event(
        db,
        action="auth.register",
        resource_type="organization",
        organization_id=org.id,
        user_id=user.id,
        resource_id=str(org.id),
        ip_address=request.client.host if request.client else None,
        metadata={"plan_tier": tier},
    )
    db.commit()
    send_verification_email(user.email, user.first_name, verify_token)

    resp = _serialize_auth_response(user, org, ROLE_AGENCY_OWNER)
    resp["email_verification_token"] = verify_token  # Returned for automated testing / dev verification
    return resp


@router.post("/login", dependencies=[Depends(rate_limit_auth)])
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    email_norm = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email_norm).first()
    if not user or not verify_password(payload.password, user.password_hash):
        log_audit_event(
            db,
            action="auth.login_failed",
            resource_type="user",
            ip_address=request.client.host if request.client else None,
            status="failure",
            metadata={"reason": "invalid_credentials"},
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

    if user.mfa_enabled:
        if not payload.mfa_code:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="MFA_REQUIRED",
            )
        secret = decrypt_value(user.mfa_secret_encrypted)
        if not secret or not verify_mfa_code(secret, payload.mfa_code):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid MFA code")

    membership = (
        db.query(OrganizationMember)
        .filter(OrganizationMember.user_id == user.id, OrganizationMember.status == "active")
        .first()
    )
    org = None
    role = "platform_super_admin" if user.is_super_admin else "read_only"
    if membership:
        org = db.query(Organization).filter(Organization.id == membership.organization_id).first()
        if org and org.status == "suspended" and not user.is_super_admin:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Organization is suspended")
        role = "platform_super_admin" if user.is_super_admin else membership.role

    user.last_login_at = datetime.now(timezone.utc)
    log_audit_event(
        db,
        action="auth.login",
        resource_type="user",
        organization_id=org.id if org else None,
        user_id=user.id,
        resource_id=str(user.id),
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return _serialize_auth_response(user, org, role)


@router.post("/refresh")
def refresh_token(payload: RefreshRequest, db: Session = Depends(get_db)):
    data = decode_token(payload.refresh_token)
    if not data or data.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    user = db.query(User).filter(User.id == data.get("sub"), User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    org = None
    role = "platform_super_admin" if user.is_super_admin else "read_only"
    if data.get("org_id"):
        org = db.query(Organization).filter(Organization.id == data["org_id"]).first()
        mem = (
            db.query(OrganizationMember)
            .filter(OrganizationMember.user_id == user.id, OrganizationMember.organization_id == org.id)
            .first()
            if org
            else None
        )
        if mem and not user.is_super_admin:
            role = mem.role
    return _serialize_auth_response(user, org, role)


@router.post("/logout")
def logout(ctx: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    log_audit_event(
        db,
        action="auth.logout",
        resource_type="user",
        organization_id=ctx.organization.id if ctx.organization else None,
        user_id=ctx.user.id,
        resource_id=str(ctx.user.id),
        ip_address=ctx.ip_address,
    )
    db.commit()
    return {"message": "Logged out successfully"}


@router.post("/verify-email")
def verify_email(token: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email_verification_token == token).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid verification token")
    user.is_email_verified = True
    user.email_verification_token = None
    db.commit()
    return {"message": "Email verified successfully"}


@router.post("/password-reset/request", dependencies=[Depends(rate_limit_auth)])
def request_password_reset(payload: PasswordResetRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    token = None
    if user:
        token = generate_secure_token(24)
        user.password_reset_token = token
        user.password_reset_expires = datetime.now(timezone.utc) + timedelta(hours=1)
        db.commit()
        send_password_reset_email(user.email, user.first_name, token)
    return {
        "message": "If an account exists for that email, a password recovery link has been generated.",
        "reset_token_dev": token,
    }


@router.post("/password-reset/confirm")
def confirm_password_reset(payload: PasswordResetConfirm, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.password_reset_token == payload.token).first()
    if not user or not user.password_reset_expires or user.password_reset_expires < datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token")
    user.password_hash = hash_password(payload.new_password)
    user.password_reset_token = None
    user.password_reset_expires = None
    db.commit()
    return {"message": "Password updated successfully"}


@router.get("/me")
def get_me(ctx: AuthContext = Depends(get_current_context)):
    return {
        "user": {
            "id": str(ctx.user.id),
            "email": ctx.user.email,
            "first_name": ctx.user.first_name,
            "last_name": ctx.user.last_name,
            "job_title": ctx.user.job_title,
            "phone": ctx.user.phone,
            "is_email_verified": ctx.user.is_email_verified,
            "is_super_admin": ctx.user.is_super_admin,
            "mfa_enabled": ctx.user.mfa_enabled,
            "role": ctx.role,
        },
        "organization": {
            "id": str(ctx.organization.id),
            "name": ctx.organization.name,
            "slug": ctx.organization.slug,
            "status": ctx.organization.status,
            "ai_enabled": ctx.organization.ai_enabled,
            "data_retention_days": ctx.organization.data_retention_days,
            "onboarding_completed": ctx.organization.onboarding_completed,
        }
        if ctx.organization
        else None,
    }


@router.patch("/me")
def update_profile(payload: ProfileUpdate, ctx: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    if payload.first_name is not None:
        ctx.user.first_name = payload.first_name.strip()
    if payload.last_name is not None:
        ctx.user.last_name = payload.last_name.strip()
    if payload.job_title is not None:
        ctx.user.job_title = payload.job_title.strip()
    if payload.phone is not None:
        ctx.user.phone = payload.phone.strip()
    db.commit()
    return {"message": "Profile updated"}


@router.post("/mfa/setup")
def setup_mfa(ctx: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    secret = generate_mfa_secret()
    ctx.user.mfa_secret_encrypted = encrypt_value(secret)
    db.commit()
    return {
        "secret": secret,
        "provisioning_uri": get_mfa_provisioning_uri(secret, ctx.user.email),
    }


@router.post("/mfa/enable")
def enable_mfa(payload: MFAVerifyRequest, ctx: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    secret = decrypt_value(ctx.user.mfa_secret_encrypted)
    if not secret or not verify_mfa_code(secret, payload.code):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid authenticator code")
    ctx.user.mfa_enabled = True
    log_audit_event(db, action="auth.mfa_enabled", resource_type="user", organization_id=ctx.organization.id if ctx.organization else None, user_id=ctx.user.id)
    db.commit()
    return {"message": "MFA enabled successfully"}


@router.post("/mfa/disable")
def disable_mfa(ctx: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    ctx.user.mfa_enabled = False
    ctx.user.mfa_secret_encrypted = None
    log_audit_event(db, action="auth.mfa_disabled", resource_type="user", organization_id=ctx.organization.id if ctx.organization else None, user_id=ctx.user.id)
    db.commit()
    return {"message": "MFA disabled"}
