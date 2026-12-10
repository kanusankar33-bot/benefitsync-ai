from datetime import date
from decimal import Decimal
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.dependencies import AuthContext, enforce_employee_limit, require_permission
from app.database import get_db
from app.models.benefits import Dependent, Employee, EmployerGroup
from app.services.audit_service import log_audit_event
from app.services.billing_service import refresh_subscription_usage

router = APIRouter(prefix="/employees", tags=["Employee Census"])


class EmployeeCreate(BaseModel):
    employer_group_id: UUID
    employee_code: str
    external_id: Optional[str] = None
    first_name: str
    middle_name: Optional[str] = None
    last_name: str
    date_of_birth: Optional[date] = None
    employment_status: str = "active"
    hire_date: Optional[date] = None
    termination_date: Optional[date] = None
    work_email: Optional[str] = None
    personal_email: Optional[str] = None
    phone_number: Optional[str] = None
    department: Optional[str] = None
    job_title: Optional[str] = None
    location: Optional[str] = None
    salary: Optional[Decimal] = None
    employment_classification: Optional[str] = "full_time"
    work_hours: Optional[Decimal] = None
    eligibility_date: Optional[date] = None


class EmployeeUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    employment_status: Optional[str] = None
    termination_date: Optional[date] = None
    work_email: Optional[str] = None
    department: Optional[str] = None
    job_title: Optional[str] = None
    location: Optional[str] = None
    employment_classification: Optional[str] = None


class DependentCreate(BaseModel):
    first_name: str
    last_name: str
    relationship_type: str
    date_of_birth: Optional[date] = None
    is_covered: bool = True


def _serialize_employee(e: Employee):
    return {
        "id": str(e.id),
        "employer_group_id": str(e.employer_group_id),
        "employer_group_name": e.employer_group.name if e.employer_group else None,
        "employee_code": e.employee_code,
        "external_id": e.external_id,
        "first_name": e.first_name,
        "middle_name": e.middle_name,
        "last_name": e.last_name,
        "date_of_birth": str(e.date_of_birth) if e.date_of_birth else None,
        "employment_status": e.employment_status,
        "hire_date": str(e.hire_date) if e.hire_date else None,
        "termination_date": str(e.termination_date) if e.termination_date else None,
        "work_email": e.work_email,
        "personal_email": e.personal_email,
        "phone_number": e.phone_number,
        "department": e.department,
        "job_title": e.job_title,
        "location": e.location,
        "salary": float(e.salary) if e.salary is not None else None,
        "employment_classification": e.employment_classification,
        "work_hours": float(e.work_hours) if e.work_hours is not None else None,
        "eligibility_date": str(e.eligibility_date) if e.eligibility_date else None,
        "dependents": [
            {
                "id": str(d.id),
                "first_name": d.first_name,
                "last_name": d.last_name,
                "relationship_type": d.relationship_type,
                "date_of_birth": str(d.date_of_birth) if d.date_of_birth else None,
                "is_covered": d.is_covered,
            }
            for d in e.dependents
        ],
        "created_at": e.created_at,
    }


@router.get("")
def list_employees(
    employer_group_id: Optional[UUID] = None,
    employment_status: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 200,
    ctx: AuthContext = Depends(require_permission("employees:read")),
    db: Session = Depends(get_db),
):
    q = db.query(Employee).filter(Employee.organization_id == ctx.org_id)
    if employer_group_id:
        q = q.filter(Employee.employer_group_id == employer_group_id)
    if employment_status:
        q = q.filter(Employee.employment_status == employment_status)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            (Employee.employee_code.ilike(like))
            | (Employee.first_name.ilike(like))
            | (Employee.last_name.ilike(like))
            | (Employee.work_email.ilike(like))
        )
    emps = q.order_by(Employee.created_at.desc()).limit(min(limit, 500)).all()
    return [_serialize_employee(e) for e in emps]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_employee(
    payload: EmployeeCreate,
    ctx: AuthContext = Depends(require_permission("employees:write")),
    db: Session = Depends(get_db),
):
    eg = (
        db.query(EmployerGroup)
        .filter(EmployerGroup.id == payload.employer_group_id, EmployerGroup.organization_id == ctx.org_id)
        .first()
    )
    if not eg:
        raise HTTPException(status_code=404, detail="Employer group not found")

    enforce_employee_limit(db, ctx.org_id, additional_count=1)

    emp = Employee(organization_id=ctx.org_id, **payload.model_dump())
    db.add(emp)
    db.flush()
    refresh_subscription_usage(db, ctx.org_id)
    log_audit_event(db, action="employee.created", resource_type="employee", organization_id=ctx.org_id, user_id=ctx.user.id, resource_id=str(emp.id))
    db.commit()
    return _serialize_employee(emp)


@router.patch("/{employee_id}")
def update_employee(
    employee_id: UUID,
    payload: EmployeeUpdate,
    ctx: AuthContext = Depends(require_permission("employees:write")),
    db: Session = Depends(get_db),
):
    emp = db.query(Employee).filter(Employee.id == employee_id, Employee.organization_id == ctx.org_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(emp, k, v)
    log_audit_event(db, action="employee.updated", resource_type="employee", organization_id=ctx.org_id, user_id=ctx.user.id, resource_id=str(emp.id))
    db.commit()
    return _serialize_employee(emp)


@router.delete("/{employee_id}")
def delete_employee(
    employee_id: UUID,
    ctx: AuthContext = Depends(require_permission("employees:write")),
    db: Session = Depends(get_db),
):
    emp = db.query(Employee).filter(Employee.id == employee_id, Employee.organization_id == ctx.org_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    db.delete(emp)
    db.flush()
    refresh_subscription_usage(db, ctx.org_id)
    db.commit()
    return {"message": "Employee deleted"}


@router.post("/{employee_id}/dependents", status_code=status.HTTP_201_CREATED)
def add_dependent(
    employee_id: UUID,
    payload: DependentCreate,
    ctx: AuthContext = Depends(require_permission("employees:write")),
    db: Session = Depends(get_db),
):
    emp = db.query(Employee).filter(Employee.id == employee_id, Employee.organization_id == ctx.org_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    dep = Dependent(
        organization_id=ctx.org_id,
        employer_group_id=emp.employer_group_id,
        employee_id=emp.id,
        employee_code_ref=emp.employee_code,
        **payload.model_dump(),
    )
    db.add(dep)
    db.commit()
    return {
        "id": str(dep.id),
        "first_name": dep.first_name,
        "last_name": dep.last_name,
        "relationship_type": dep.relationship_type,
        "date_of_birth": str(dep.date_of_birth) if dep.date_of_birth else None,
        "is_covered": dep.is_covered,
    }
