from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.dependencies import AuthContext, enforce_feature, require_permission
from app.database import get_db
from app.models.benefits import EmployerGroup
from app.models.validation import ValidationResult, ValidationRule
from app.services.audit_service import log_audit_event
from app.services.validation_engine import ensure_system_rules

router = APIRouter(prefix="/validation", tags=["Validation Engine"])


class CustomRuleCreate(BaseModel):
    rule_code: str
    name: str
    description: str
    category: str = "custom"
    severity: str = "high"
    applicable_report_types: List[str] = ["employee_census", "benefits_enrollment"]
    conditions: Dict[str, Any]
    error_message_template: str
    recommended_correction: str


class RuleToggleRequest(BaseModel):
    is_enabled: bool


class ResolveResultRequest(BaseModel):
    status: str  # resolved, ignored, open
    resolution_notes: Optional[str] = None


@router.get("/rules")
def list_validation_rules(
    ctx: AuthContext = Depends(require_permission("validation:read")),
    db: Session = Depends(get_db),
):
    ensure_system_rules(db)
    db.commit()
    sys_rules = db.query(ValidationRule).filter(ValidationRule.organization_id.is_(None)).order_by(ValidationRule.rule_code).all()
    org_rules = db.query(ValidationRule).filter(ValidationRule.organization_id == ctx.org_id).order_by(ValidationRule.rule_code).all()
    org_override = {r.rule_code: r for r in org_rules}

    output = []
    for sr in sys_rules:
        eff = org_override.get(sr.rule_code, sr)
        output.append({
            "id": str(eff.id),
            "rule_code": eff.rule_code,
            "name": eff.name,
            "description": eff.description,
            "category": eff.category,
            "severity": eff.severity,
            "applicable_report_types": eff.applicable_report_types,
            "conditions": eff.conditions,
            "is_enabled": eff.is_enabled,
            "is_system_rule": True,
            "error_message_template": eff.error_message_template,
            "recommended_correction": eff.recommended_correction,
        })
    for r in org_rules:
        if not r.is_system_rule:
            output.append({
                "id": str(r.id),
                "rule_code": r.rule_code,
                "name": r.name,
                "description": r.description,
                "category": r.category,
                "severity": r.severity,
                "applicable_report_types": r.applicable_report_types,
                "conditions": r.conditions,
                "is_enabled": r.is_enabled,
                "is_system_rule": False,
                "error_message_template": r.error_message_template,
                "recommended_correction": r.recommended_correction,
            })
    return output


@router.post("/rules", status_code=status.HTTP_201_CREATED)
def create_custom_rule(
    payload: CustomRuleCreate,
    ctx: AuthContext = Depends(require_permission("validation:rules")),
    db: Session = Depends(get_db),
):
    enforce_feature(db, ctx.org_id, "custom_validation_rules")
    rule = ValidationRule(
        organization_id=ctx.org_id,
        is_system_rule=False,
        is_enabled=True,
        **payload.model_dump(),
    )
    db.add(rule)
    log_audit_event(db, action="validation.rule_created", resource_type="validation_rule", organization_id=ctx.org_id, user_id=ctx.user.id, metadata={"rule_code": payload.rule_code})
    db.commit()
    return {"id": str(rule.id), "rule_code": rule.rule_code, "name": rule.name}


@router.patch("/rules/{rule_code}/toggle")
def toggle_rule(
    rule_code: str,
    payload: RuleToggleRequest,
    ctx: AuthContext = Depends(require_permission("validation:rules")),
    db: Session = Depends(get_db),
):
    org_rule = (
        db.query(ValidationRule)
        .filter(ValidationRule.organization_id == ctx.org_id, ValidationRule.rule_code == rule_code)
        .first()
    )
    if org_rule:
        org_rule.is_enabled = payload.is_enabled
    else:
        sys_rule = db.query(ValidationRule).filter(ValidationRule.organization_id.is_(None), ValidationRule.rule_code == rule_code).first()
        if not sys_rule:
            raise HTTPException(status_code=404, detail="Validation rule not found")
        db.add(
            ValidationRule(
                organization_id=ctx.org_id,
                rule_code=sys_rule.rule_code,
                name=sys_rule.name,
                description=sys_rule.description,
                category=sys_rule.category,
                severity=sys_rule.severity,
                applicable_report_types=sys_rule.applicable_report_types,
                conditions=sys_rule.conditions,
                is_enabled=payload.is_enabled,
                is_system_rule=True,
                error_message_template=sys_rule.error_message_template,
                recommended_correction=sys_rule.recommended_correction,
            )
        )
    db.commit()
    return {"rule_code": rule_code, "is_enabled": payload.is_enabled}


@router.get("/results")
def list_validation_results(
    employer_group_id: Optional[UUID] = None,
    severity: Optional[str] = None,
    status_filter: Optional[str] = None,
    limit: int = 200,
    ctx: AuthContext = Depends(require_permission("validation:read")),
    db: Session = Depends(get_db),
):
    q = db.query(ValidationResult).filter(ValidationResult.organization_id == ctx.org_id)
    if employer_group_id:
        q = q.filter(ValidationResult.employer_group_id == employer_group_id)
    if severity:
        q = q.filter(ValidationResult.severity == severity)
    if status_filter:
        q = q.filter(ValidationResult.status == status_filter)

    eg_map = {
        str(eg.id): eg.name
        for eg in db.query(EmployerGroup).filter(EmployerGroup.organization_id == ctx.org_id).all()
    }
    items = q.order_by(ValidationResult.created_at.desc()).limit(min(limit, 500)).all()
    return [
        {
            "id": str(r.id),
            "employer_group_id": str(r.employer_group_id),
            "employer_group_name": eg_map.get(str(r.employer_group_id), "Unknown"),
            "import_id": str(r.import_id) if r.import_id else None,
            "rule_code": r.rule_code,
            "rule_name": r.rule_name,
            "category": r.category,
            "severity": r.severity,
            "row_number": r.row_number,
            "employee_code": r.employee_code,
            "field_name": r.field_name,
            "observed_value": r.observed_value,
            "error_message": r.error_message,
            "recommended_correction": r.recommended_correction,
            "source_file": r.source_file,
            "status": r.status,
            "resolution_notes": r.resolution_notes,
            "created_at": r.created_at,
        }
        for r in items
    ]


@router.patch("/results/{result_id}")
def resolve_validation_result(
    result_id: UUID,
    payload: ResolveResultRequest,
    ctx: AuthContext = Depends(require_permission("validation:write")),
    db: Session = Depends(get_db),
):
    if payload.status not in ("open", "resolved", "ignored"):
        raise HTTPException(status_code=400, detail="Invalid status")
    item = (
        db.query(ValidationResult)
        .filter(ValidationResult.id == result_id, ValidationResult.organization_id == ctx.org_id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Validation result not found")
    item.status = payload.status
    item.resolution_notes = payload.resolution_notes
    if payload.status in ("resolved", "ignored"):
        item.resolved_by_id = ctx.user.id
        item.resolved_at = datetime.now(timezone.utc)
    log_audit_event(db, action="validation.result_updated", resource_type="validation_result", organization_id=ctx.org_id, user_id=ctx.user.id, resource_id=str(item.id), metadata={"status": payload.status})
    db.commit()
    return {"id": str(item.id), "status": item.status}
