from typing import List, Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.dependencies import AuthContext, get_current_context
from app.database import get_db
from app.services.ai_assistant import answer_assistant_query
from app.services.file_parser import suggest_column_mapping

router = APIRouter(prefix="/assistant", tags=["BenefitSync Assistant"])


class AssistantQueryRequest(BaseModel):
    question: str
    context_type: Optional[str] = None
    context_id: Optional[str] = None


class MappingSuggestRequest(BaseModel):
    columns: List[str]
    report_type: str = "employee_census"


@router.post("/ask")
def ask_assistant(
    payload: AssistantQueryRequest,
    ctx: AuthContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    return answer_assistant_query(
        db=db,
        organization=ctx.organization,
        question=payload.question,
        context_type=payload.context_type,
        context_id=payload.context_id,
    )


@router.post("/suggest-mapping")
def suggest_mapping(
    payload: MappingSuggestRequest,
    ctx: AuthContext = Depends(get_current_context),
):
    return {
        "report_type": payload.report_type,
        "suggested_mapping": suggest_column_mapping(payload.columns, payload.report_type),
    }
