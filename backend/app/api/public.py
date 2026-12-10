from typing import Optional
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.operations import LeadCapture

router = APIRouter(prefix="/public", tags=["Public & Marketing"])


class LeadCreate(BaseModel):
    lead_type: str = "demo"  # demo, contact, newsletter
    full_name: str
    email: EmailStr
    company_name: Optional[str] = None
    employer_groups_managed: Optional[str] = None
    message: Optional[str] = None


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "service": "BenefitSync AI API", "database": "connected"}


@router.post("/leads", status_code=status.HTTP_201_CREATED)
def submit_lead(payload: LeadCreate, db: Session = Depends(get_db)):
    lead = LeadCapture(
        lead_type=payload.lead_type,
        full_name=payload.full_name.strip(),
        email=payload.email.lower().strip(),
        company_name=payload.company_name,
        employer_groups_managed=payload.employer_groups_managed,
        message=payload.message,
    )
    db.add(lead)
    db.commit()
    return {
        "id": str(lead.id),
        "message": "Thank you! Our team has received your request and will respond within one business day.",
    }
