from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from app.core.dependencies import AuthContext, get_current_context, require_permission
from app.core.permissions import ORG_ROLES
from app.core.security import generate_secure_token, hash_password
from app.database import get_db
from app.models.organization import OrganizationMember, TeamInvitation, User
from app.services.audit_service import log_audit_event
from app.services.email_service import send_team_invitation_email

router = APIRouter(prefix="/organizations", tags=["Organizations & Team"])


class OrgUpdateRequest(BaseModel):
    name: Optional[str] = None
    contact_email: Optional[str] = None
    phone: Optional[str] = None
    website: Optional[str] = None
    ai_enabled: Optional[bool] = None
    data_retention_days: Optional[int] = None
    notification_preferences: Optional[Dict[str, Any]] = None
    onboarding_completed: Optional[bool] = None


class InviteMemberRequest(BaseModel):
    email: EmailStr
    role: str = "benefits_manager"


class UpdateMemberRoleRequest(BaseModel):
    role: str


class AcceptInviteRequest(BaseModel):
    token: str
    first_name: str
    last_name: str
    password: str


@router.get("/current")
def get_current_org(ctx: AuthContext = Depends(get_current_context)):
    org = ctx.organization
    if not org:
        raise HTTPException(status_code=404, detail="No active organization")
    return {
        "id": str(org.id),
        "name": org.name,
        "slug": org.slug,
        "status": org.status,
        "contact_email": org.contact_email,
        "phone": org.phone,
        "website": org.website,
        "ai_enabled": org.ai_enabled,
        "data_retention_days": org.data_retention_days,
        "notification_preferences": org.notification_preferences or {},
        "onboarding_completed": org.onboarding_completed,
        "created_at": org.created_at,
    }


@router.patch("/current")
def update_current_org(
    payload: OrgUpdateRequest,
    ctx: AuthContext = Depends(require_permission("org:manage")),
    db: Session = Depends(get_db),
):
    org = ctx.organization
    for field in ("name", "contact_email", "phone", "website", "ai_enabled", "data_retention_days", "notification_preferences", "onboarding_completed"):
        val = getattr(payload, field)
        if val is not None:
            setattr(org, field, val)
    log_audit_event(db, action="org.updated", resource_type="organization", organization_id=org.id, user_id=ctx.user.id, resource_id=str(org.id))
    db.commit()
    return {"message": "Organization updated", "id": str(org.id)}


@router.get("/members")
def list_members(ctx: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    members = (
        db.query(OrganizationMember)
        .filter(OrganizationMember.organization_id == ctx.org_id)
        .all()
    )
    return [
        {
            "id": str(m.id),
            "user_id": str(m.user.id),
            "email": m.user.email,
            "first_name": m.user.first_name,
            "last_name": m.user.last_name,
            "role": m.role,
            "status": m.status,
            "joined_at": m.joined_at,
        }
        for m in members
    ]


@router.patch("/members/{member_id}")
def update_member_role(
    member_id: UUID,
    payload: UpdateMemberRoleRequest,
    ctx: AuthContext = Depends(require_permission("team:manage")),
    db: Session = Depends(get_db),
):
    if payload.role not in ORG_ROLES:
        raise HTTPException(status_code=400, detail=f"Invalid role. Allowed: {ORG_ROLES}")
    member = (
        db.query(OrganizationMember)
        .filter(OrganizationMember.id == member_id, OrganizationMember.organization_id == ctx.org_id)
        .first()
    )
    if not member:
        raise HTTPException(status_code=404, detail="Team member not found")
    member.role = payload.role
    log_audit_event(db, action="team.role_updated", resource_type="organization_member", organization_id=ctx.org_id, user_id=ctx.user.id, resource_id=str(member.id), metadata={"role": payload.role})
    db.commit()
    return {"message": "Role updated"}


@router.delete("/members/{member_id}")
def remove_member(
    member_id: UUID,
    ctx: AuthContext = Depends(require_permission("team:manage")),
    db: Session = Depends(get_db),
):
    member = (
        db.query(OrganizationMember)
        .filter(OrganizationMember.id == member_id, OrganizationMember.organization_id == ctx.org_id)
        .first()
    )
    if not member:
        raise HTTPException(status_code=404, detail="Team member not found")
    if member.user_id == ctx.user.id:
        raise HTTPException(status_code=400, detail="Cannot remove yourself from the organization")
    db.delete(member)
    log_audit_event(db, action="team.member_removed", resource_type="organization_member", organization_id=ctx.org_id, user_id=ctx.user.id, resource_id=str(member_id))
    db.commit()
    return {"message": "Team member removed"}


@router.get("/invitations")
def list_invitations(ctx: AuthContext = Depends(get_current_context), db: Session = Depends(get_db)):
    invites = (
        db.query(TeamInvitation)
        .filter(TeamInvitation.organization_id == ctx.org_id)
        .order_by(TeamInvitation.created_at.desc())
        .all()
    )
    return [
        {
            "id": str(i.id),
            "email": i.email,
            "role": i.role,
            "status": i.status,
            "token": i.token,
            "expires_at": i.expires_at,
            "created_at": i.created_at,
        }
        for i in invites
    ]


@router.post("/invitations", status_code=status.HTTP_201_CREATED)
def invite_member(
    payload: InviteMemberRequest,
    ctx: AuthContext = Depends(require_permission("team:manage")),
    db: Session = Depends(get_db),
):
    if payload.role not in ORG_ROLES:
        raise HTTPException(status_code=400, detail=f"Invalid role. Allowed: {ORG_ROLES}")
    inv = TeamInvitation(
        organization_id=ctx.org_id,
        email=payload.email.lower().strip(),
        role=payload.role,
        token=generate_secure_token(24),
        invited_by_id=ctx.user.id,
        status="pending",
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    db.add(inv)
    log_audit_event(db, action="team.invited", resource_type="team_invitation", organization_id=ctx.org_id, user_id=ctx.user.id, metadata={"role": payload.role})
    db.commit()
    send_team_invitation_email(inv.email, ctx.organization.name, inv.role, inv.token)
    return {"id": str(inv.id), "email": inv.email, "role": inv.role, "token": inv.token, "status": inv.status}


@router.post("/invitations/accept")
def accept_invitation(payload: AcceptInviteRequest, db: Session = Depends(get_db)):
    inv = db.query(TeamInvitation).filter(TeamInvitation.token == payload.token, TeamInvitation.status == "pending").first()
    if not inv or inv.expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Invalid or expired invitation")

    user = db.query(User).filter(User.email == inv.email).first()
    if not user:
        user = User(
            email=inv.email,
            password_hash=hash_password(payload.password),
            first_name=payload.first_name.strip(),
            last_name=payload.last_name.strip(),
            is_email_verified=True,
        )
        db.add(user)
        db.flush()

    existing = (
        db.query(OrganizationMember)
        .filter(OrganizationMember.organization_id == inv.organization_id, OrganizationMember.user_id == user.id)
        .first()
    )
    if not existing:
        db.add(
            OrganizationMember(
                organization_id=inv.organization_id,
                user_id=user.id,
                role=inv.role,
                status="active",
                invited_by_id=inv.invited_by_id,
            )
        )
    inv.status = "accepted"
    db.commit()
    return {"message": "Invitation accepted. You may now log in."}
