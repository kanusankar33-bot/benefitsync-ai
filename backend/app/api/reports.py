from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.core.dependencies import AuthContext, require_permission
from app.database import get_db
from app.services.audit_service import log_audit_event
from app.services.report_generator import REPORT_TYPES, build_report_dataset, export_report

router = APIRouter(prefix="/reports", tags=["Reports & Exports"])


@router.get("/types")
def list_report_types(ctx: AuthContext = Depends(require_permission("reports:read"))):
    return [{"key": k, "title": v} for k, v in REPORT_TYPES.items()]


@router.get("/preview/{report_type}")
def preview_report(
    report_type: str,
    employer_group_id: Optional[UUID] = None,
    ctx: AuthContext = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
):
    if report_type not in REPORT_TYPES:
        raise HTTPException(status_code=400, detail=f"Unknown report type '{report_type}'")
    dataset = build_report_dataset(db, ctx.org_id, report_type, employer_group_id)
    dataset["rows"] = dataset["rows"][:100]
    return dataset


@router.get("/export/{report_type}")
def download_report(
    report_type: str,
    format: str = "csv",
    employer_group_id: Optional[UUID] = None,
    ctx: AuthContext = Depends(require_permission("reports:export")),
    db: Session = Depends(get_db),
):
    if report_type not in REPORT_TYPES:
        raise HTTPException(status_code=400, detail=f"Unknown report type '{report_type}'")
    if format not in ("csv", "xlsx", "pdf"):
        raise HTTPException(status_code=400, detail="Supported formats: csv, xlsx, pdf")

    dataset = build_report_dataset(db, ctx.org_id, report_type, employer_group_id)
    content, media_type, filename = export_report(dataset, format)
    log_audit_event(
        db,
        action="report.exported",
        resource_type="report",
        organization_id=ctx.org_id,
        user_id=ctx.user.id,
        metadata={"report_type": report_type, "format": format, "records": dataset["total_records"]},
    )
    db.commit()

    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
