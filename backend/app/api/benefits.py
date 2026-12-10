from datetime import date
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.dependencies import AuthContext, require_permission
from app.database import get_db
from app.models.benefits import BenefitEnrollment, BenefitPlan, Carrier, Employee, EmployerGroup
from app.services.audit_service import log_audit_event

router = APIRouter(prefix="/benefits", tags=["Benefits Management"])

BENEFIT_CATEGORIES = [
    {"key": "medical", "label": "Medical"},
    {"key": "dental", "label": "Dental"},
    {"key": "vision", "label": "Vision"},
    {"key": "basic_life", "label": "Basic Life"},
    {"key": "supplemental_life", "label": "Supplemental Life"},
    {"key": "short_term_disability", "label": "Short-Term Disability"},
    {"key": "long_term_disability", "label": "Long-Term Disability"},
    {"key": "accident", "label": "Accident Insurance"},
    {"key": "critical_illness", "label": "Critical Illness"},
    {"key": "hospital_indemnity", "label": "Hospital Indemnity"},
    {"key": "cancer_coverage", "label": "Cancer Coverage"},
    {"key": "hsa", "label": "HSA"},
    {"key": "fsa", "label": "FSA"},
    {"key": "dependent_coverage", "label": "Dependent Coverage"},
    {"key": "employer_contributions", "label": "Employer Contributions"},
    {"key": "voluntary_benefits", "label": "Voluntary Benefits"},
]


class CarrierCreate(BaseModel):
    name: str
    carrier_code: Optional[str] = None
    portal_url: Optional[str] = None
    contact_email: Optional[str] = None
    supported_categories: List[str] = []


class BenefitPlanCreate(BaseModel):
    employer_group_id: UUID
    carrier_name: Optional[str] = None
    benefit_category: str
    plan_name: str
    plan_code: Optional[str] = None
    effective_date: Optional[date] = None
    renewal_date: Optional[date] = None
    employer_contribution_default: Optional[Decimal] = None
    allowed_tiers: List[str] = ["EE", "ES", "EC", "FAM"]


class EnrollmentCreate(BaseModel):
    employer_group_id: UUID
    employee_code: str
    benefit_category: str
    plan_name: str
    coverage_tier: Optional[str] = "EE"
    coverage_amount: Optional[Decimal] = None
    employee_contribution: Optional[Decimal] = None
    employer_contribution: Optional[Decimal] = None
    effective_date: Optional[date] = None
    termination_date: Optional[date] = None
    enrollment_status: str = "active"
    carrier_name: Optional[str] = None


@router.get("/categories")
def get_benefit_categories():
    return BENEFIT_CATEGORIES


@router.get("/carriers")
def list_carriers(ctx: AuthContext = Depends(require_permission("benefits:read")), db: Session = Depends(get_db)):
    items = db.query(Carrier).filter(Carrier.organization_id == ctx.org_id).order_by(Carrier.name).all()
    return [
        {
            "id": str(c.id),
            "name": c.name,
            "carrier_code": c.carrier_code,
            "portal_url": c.portal_url,
            "contact_email": c.contact_email,
            "supported_categories": c.supported_categories or [],
        }
        for c in items
    ]


@router.post("/carriers", status_code=status.HTTP_201_CREATED)
def create_carrier(payload: CarrierCreate, ctx: AuthContext = Depends(require_permission("benefits:write")), db: Session = Depends(get_db)):
    c = Carrier(organization_id=ctx.org_id, **payload.model_dump())
    db.add(c)
    db.commit()
    return {"id": str(c.id), "name": c.name, "carrier_code": c.carrier_code}


@router.get("/plans")
def list_plans(
    employer_group_id: Optional[UUID] = None,
    ctx: AuthContext = Depends(require_permission("benefits:read")),
    db: Session = Depends(get_db),
):
    q = db.query(BenefitPlan).filter(BenefitPlan.organization_id == ctx.org_id)
    if employer_group_id:
        q = q.filter(BenefitPlan.employer_group_id == employer_group_id)
    plans = q.order_by(BenefitPlan.created_at.desc()).all()
    return [
        {
            "id": str(p.id),
            "employer_group_id": str(p.employer_group_id),
            "employer_group_name": p.employer_group.name if p.employer_group else None,
            "carrier_name": p.carrier_name,
            "benefit_category": p.benefit_category,
            "plan_name": p.plan_name,
            "plan_code": p.plan_code,
            "effective_date": str(p.effective_date) if p.effective_date else None,
            "renewal_date": str(p.renewal_date) if p.renewal_date else None,
            "employer_contribution_default": float(p.employer_contribution_default) if p.employer_contribution_default is not None else None,
            "allowed_tiers": p.allowed_tiers or [],
            "is_active": p.is_active,
        }
        for p in plans
    ]


@router.post("/plans", status_code=status.HTTP_201_CREATED)
def create_plan(payload: BenefitPlanCreate, ctx: AuthContext = Depends(require_permission("benefits:write")), db: Session = Depends(get_db)):
    eg = db.query(EmployerGroup).filter(EmployerGroup.id == payload.employer_group_id, EmployerGroup.organization_id == ctx.org_id).first()
    if not eg:
        raise HTTPException(status_code=404, detail="Employer group not found")
    p = BenefitPlan(organization_id=ctx.org_id, **payload.model_dump())
    db.add(p)
    db.commit()
    return {"id": str(p.id), "plan_name": p.plan_name, "benefit_category": p.benefit_category}


@router.get("/enrollments")
def list_enrollments(
    employer_group_id: Optional[UUID] = None,
    benefit_category: Optional[str] = None,
    enrollment_status: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 200,
    ctx: AuthContext = Depends(require_permission("benefits:read")),
    db: Session = Depends(get_db),
):
    q = db.query(BenefitEnrollment).filter(BenefitEnrollment.organization_id == ctx.org_id)
    if employer_group_id:
        q = q.filter(BenefitEnrollment.employer_group_id == employer_group_id)
    if benefit_category:
        q = q.filter(BenefitEnrollment.benefit_category == benefit_category)
    if enrollment_status:
        q = q.filter(BenefitEnrollment.enrollment_status == enrollment_status)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            (BenefitEnrollment.employee_code.ilike(like))
            | (BenefitEnrollment.plan_name.ilike(like))
            | (BenefitEnrollment.carrier_name.ilike(like))
        )
    items = q.order_by(BenefitEnrollment.updated_at.desc()).limit(min(limit, 500)).all()
    return [
        {
            "id": str(e.id),
            "employer_group_id": str(e.employer_group_id),
            "employer_group_name": e.employer_group.name if e.employer_group else None,
            "employee_id": str(e.employee_id) if e.employee_id else None,
            "employee_code": e.employee_code,
            "benefit_category": e.benefit_category,
            "plan_name": e.plan_name,
            "coverage_tier": e.coverage_tier,
            "coverage_amount": float(e.coverage_amount) if e.coverage_amount is not None else None,
            "employee_contribution": float(e.employee_contribution) if e.employee_contribution is not None else None,
            "employer_contribution": float(e.employer_contribution) if e.employer_contribution is not None else None,
            "effective_date": str(e.effective_date) if e.effective_date else None,
            "termination_date": str(e.termination_date) if e.termination_date else None,
            "enrollment_status": e.enrollment_status,
            "carrier_name": e.carrier_name,
            "source_file_name": e.source_file_name,
            "updated_at": e.updated_at,
        }
        for e in items
    ]


@router.post("/enrollments", status_code=status.HTTP_201_CREATED)
def create_enrollment(payload: EnrollmentCreate, ctx: AuthContext = Depends(require_permission("benefits:write")), db: Session = Depends(get_db)):
    eg = db.query(EmployerGroup).filter(EmployerGroup.id == payload.employer_group_id, EmployerGroup.organization_id == ctx.org_id).first()
    if not eg:
        raise HTTPException(status_code=404, detail="Employer group not found")

    emp = (
        db.query(Employee)
        .filter(
            Employee.organization_id == ctx.org_id,
            Employee.employer_group_id == eg.id,
            Employee.employee_code == payload.employee_code.strip(),
        )
        .first()
    )
    enr = BenefitEnrollment(
        organization_id=ctx.org_id,
        employee_id=emp.id if emp else None,
        source_file_name="Manual Entry",
        **payload.model_dump(),
    )
    db.add(enr)
    log_audit_event(db, action="enrollment.created", resource_type="benefit_enrollment", organization_id=ctx.org_id, user_id=ctx.user.id, metadata={"category": payload.benefit_category})
    db.commit()
    return {"id": str(enr.id), "employee_code": enr.employee_code, "plan_name": enr.plan_name}
