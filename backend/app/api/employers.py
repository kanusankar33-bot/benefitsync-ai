from datetime import date
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.dependencies import AuthContext, enforce_employer_limit, require_permission
from app.core.security import encrypt_value
from app.database import get_db
from app.models.benefits import BenefitEnrollment, BenefitPlan, Employee, EmployerGroup
from app.models.imports import ImportJob
from app.services.audit_service import log_audit_event
from app.services.billing_service import refresh_subscription_usage

router = APIRouter(prefix="/employers", tags=["Employer Groups"])


class EmployerCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    employer_code: str = Field(min_length=1, max_length=64)
    tax_id: Optional[str] = None
    address_line1: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    postal_code: Optional[str] = None
    contact_name: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    expected_employee_count: int = 0
    renewal_date: Optional[date] = None
    status: str = "active"
    assigned_admin_ids: List[str] = []
    notes: Optional[str] = None


class EmployerUpdate(BaseModel):
    name: Optional[str] = None
    employer_code: Optional[str] = None
    tax_id: Optional[str] = None
    address_line1: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    postal_code: Optional[str] = None
    contact_name: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    expected_employee_count: Optional[int] = None
    renewal_date: Optional[date] = None
    status: Optional[str] = None
    assigned_admin_ids: Optional[List[str]] = None
    notes: Optional[str] = None


def _serialize_employer(db: Session, eg: EmployerGroup):
    emp_count = db.query(Employee).filter(Employee.employer_group_id == eg.id).count()
    plan_count = db.query(BenefitPlan).filter(BenefitPlan.employer_group_id == eg.id).count()
    enr_count = db.query(BenefitEnrollment).filter(BenefitEnrollment.employer_group_id == eg.id).count()
    imp_count = db.query(ImportJob).filter(ImportJob.employer_group_id == eg.id).count()
    return {
        "id": str(eg.id),
        "name": eg.name,
        "employer_code": eg.employer_code,
        "tax_id_masked": f"**-***{eg.tax_id_last4}" if eg.tax_id_last4 else None,
        "address_line1": eg.address_line1,
        "city": eg.city,
        "state": eg.state,
        "postal_code": eg.postal_code,
        "contact_name": eg.contact_name,
        "contact_email": eg.contact_email,
        "contact_phone": eg.contact_phone,
        "expected_employee_count": eg.expected_employee_count,
        "actual_employee_count": emp_count,
        "benefit_plans_count": plan_count,
        "enrollments_count": enr_count,
        "imports_count": imp_count,
        "renewal_date": str(eg.renewal_date) if eg.renewal_date else None,
        "status": eg.status,
        "assigned_admin_ids": eg.assigned_admin_ids or [],
        "notes": eg.notes,
        "created_at": eg.created_at,
    }


@router.get("")
def list_employers(
    search: Optional[str] = None,
    status_filter: Optional[str] = None,
    ctx: AuthContext = Depends(require_permission("employers:read")),
    db: Session = Depends(get_db),
):
    q = db.query(EmployerGroup).filter(EmployerGroup.organization_id == ctx.org_id)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter((EmployerGroup.name.ilike(like)) | (EmployerGroup.employer_code.ilike(like)))
    if status_filter:
        q = q.filter(EmployerGroup.status == status_filter)
    groups = q.order_by(EmployerGroup.created_at.desc()).all()
    return [_serialize_employer(db, g) for g in groups]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_employer(
    payload: EmployerCreate,
    ctx: AuthContext = Depends(require_permission("employers:write")),
    db: Session = Depends(get_db),
):
    enforce_employer_limit(db, ctx.org_id)

    tax_enc = encrypt_value(payload.tax_id) if payload.tax_id else None
    tax_last4 = payload.tax_id.strip()[-4:] if payload.tax_id and len(payload.tax_id.strip()) >= 4 else None

    eg = EmployerGroup(
        organization_id=ctx.org_id,
        name=payload.name.strip(),
        employer_code=payload.employer_code.strip().upper(),
        tax_id_encrypted=tax_enc,
        tax_id_last4=tax_last4,
        address_line1=payload.address_line1,
        city=payload.city,
        state=payload.state,
        postal_code=payload.postal_code,
        contact_name=payload.contact_name,
        contact_email=payload.contact_email,
        contact_phone=payload.contact_phone,
        expected_employee_count=payload.expected_employee_count,
        renewal_date=payload.renewal_date,
        status=payload.status,
        assigned_admin_ids=payload.assigned_admin_ids,
        notes=payload.notes,
    )
    db.add(eg)
    db.flush()
    refresh_subscription_usage(db, ctx.org_id)
    log_audit_event(db, action="employer.created", resource_type="employer_group", organization_id=ctx.org_id, user_id=ctx.user.id, resource_id=str(eg.id))
    db.commit()
    return _serialize_employer(db, eg)


@router.get("/{employer_id}")
def get_employer(
    employer_id: UUID,
    ctx: AuthContext = Depends(require_permission("employers:read")),
    db: Session = Depends(get_db),
):
    eg = (
        db.query(EmployerGroup)
        .filter(EmployerGroup.id == employer_id, EmployerGroup.organization_id == ctx.org_id)
        .first()
    )
    if not eg:
        raise HTTPException(status_code=404, detail="Employer group not found")
    return _serialize_employer(db, eg)


@router.patch("/{employer_id}")
def update_employer(
    employer_id: UUID,
    payload: EmployerUpdate,
    ctx: AuthContext = Depends(require_permission("employers:write")),
    db: Session = Depends(get_db),
):
    eg = (
        db.query(EmployerGroup)
        .filter(EmployerGroup.id == employer_id, EmployerGroup.organization_id == ctx.org_id)
        .first()
    )
    if not eg:
        raise HTTPException(status_code=404, detail="Employer group not found")

    data = payload.model_dump(exclude_unset=True)
    if "tax_id" in data:
        raw_tax = data.pop("tax_id")
        if raw_tax:
            eg.tax_id_encrypted = encrypt_value(raw_tax)
            eg.tax_id_last4 = raw_tax.strip()[-4:]
    for k, v in data.items():
        setattr(eg, k, v)

    log_audit_event(db, action="employer.updated", resource_type="employer_group", organization_id=ctx.org_id, user_id=ctx.user.id, resource_id=str(eg.id))
    db.commit()
    return _serialize_employer(db, eg)


@router.delete("/{employer_id}")
def delete_employer(
    employer_id: UUID,
    ctx: AuthContext = Depends(require_permission("employers:write")),
    db: Session = Depends(get_db),
):
    eg = (
        db.query(EmployerGroup)
        .filter(EmployerGroup.id == employer_id, EmployerGroup.organization_id == ctx.org_id)
        .first()
    )
    if not eg:
        raise HTTPException(status_code=404, detail="Employer group not found")
    db.delete(eg)
    db.flush()
    refresh_subscription_usage(db, ctx.org_id)
    log_audit_event(db, action="employer.deleted", resource_type="employer_group", organization_id=ctx.org_id, user_id=ctx.user.id, resource_id=str(employer_id))
    db.commit()
    return {"message": "Employer group deleted"}
