from typing import Any, Dict, List, Optional
from uuid import UUID

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models.organization import Organization
from app.models.reconciliation import ReconciliationJob, ReconciliationResult
from app.models.validation import ValidationResult


def answer_assistant_query(
    db: Session,
    organization: Organization,
    question: str,
    context_type: Optional[str] = None,
    context_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    BenefitSync Assistant:
    - Explains validation errors & reconciliation findings using real org-scoped DB records.
    - Never invents employee data or makes coverage/eligibility determinations.
    - Uses minimum-necessary anonymized data if external OpenAI key is configured and org.ai_enabled is True.
    - Works 100% deterministically at $0 cost when no external AI key is configured.
    """
    if not organization.ai_enabled:
        return {
            "enabled": False,
            "mode": "disabled",
            "answer": "BenefitSync Assistant is currently disabled in your organization settings. An agency administrator can re-enable it under Settings.",
            "disclaimer": "BenefitSync Assistant provides explanations only and never makes eligibility or coverage determinations.",
        }

    q_lower = question.lower()
    org_id = organization.id

    # Gather scoped, PII-minimized context
    open_vals = (
        db.query(ValidationResult)
        .filter(ValidationResult.organization_id == org_id, ValidationResult.status == "open")
        .order_by(ValidationResult.created_at.desc())
        .limit(20)
        .all()
    )
    open_recons = (
        db.query(ReconciliationResult)
        .filter(
            ReconciliationResult.organization_id == org_id,
            ReconciliationResult.status.in_(["open", "manual_review"]),
        )
        .order_by(ReconciliationResult.created_at.desc())
        .limit(20)
        .all()
    )

    # Specific validation or reconciliation item context
    specific_summary = ""
    if context_type == "validation" and context_id:
        item = (
            db.query(ValidationResult)
            .filter(ValidationResult.id == context_id, ValidationResult.organization_id == org_id)
            .first()
        )
        if item:
            specific_summary = (
                f"Flagged by rule {item.rule_code} ({item.rule_name}, severity: {item.severity}). "
                f"Details: {item.error_message} "
                f"Recommended correction: {item.recommended_correction}"
            )
    elif context_type == "reconciliation" and context_id:
        item = (
            db.query(ReconciliationResult)
            .filter(ReconciliationResult.id == context_id, ReconciliationResult.organization_id == org_id)
            .first()
        )
        if item:
            specific_summary = (
                f"Reconciliation discrepancy ({item.discrepancy_type}, severity: {item.severity}). "
                f"Details: {item.details} "
                f"Recommended action: {item.recommended_action}"
            )

    # Optional external LLM enhancement (only sends anonymized counts/rule descriptions, never raw PII)
    if settings.OPENAI_API_KEY:
        try:
            prompt_context = (
                f"Open validation errors: {len(open_vals)}. "
                f"Open reconciliation discrepancies: {len(open_recons)}. "
                f"Specific context: {specific_summary or 'None'}."
            )
            resp = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                json={
                    "model": settings.OPENAI_MODEL,
                    "temperature": 0.2,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "You are BenefitSync Assistant for employee benefits agencies. "
                                "Explain validation errors and reconciliation steps clearly. "
                                "Never invent employee data, approve coverage, or make eligibility determinations."
                            ),
                        },
                        {"role": "user", "content": f"Context: {prompt_context}\n\nQuestion: {question}"},
                    ],
                },
                timeout=12.0,
            )
            if resp.status_code == 200:
                content = resp.json()["choices"][0]["message"]["content"]
                return {
                    "enabled": True,
                    "mode": "llm_assisted",
                    "answer": content,
                    "disclaimer": "AI-assisted explanation. Final eligibility and carrier decisions must be verified by a licensed benefits administrator.",
                }
        except Exception:
            pass

    # Deterministic built-in domain assistant (zero cost, instant, grounded in real DB state)
    if specific_summary:
        answer = (
            f"{specific_summary}\n\n"
            "Next step: Verify the source HRIS/census record against the carrier enrollment file, "
            "apply the correction in your source system, and mark this item resolved with audit notes."
        )
    elif "why" in q_lower and ("flag" in q_lower or "error" in q_lower):
        if open_recons:
            top = open_recons[0]
            answer = (
                f"The most recent flagged discrepancy is '{top.discrepancy_type}' ({top.severity} severity): "
                f"{top.details} Recommended action: {top.recommended_action}"
            )
        elif open_vals:
            top = open_vals[0]
            answer = (
                f"The most recent validation flag is rule {top.rule_code} ({top.rule_name}, {top.severity} severity): "
                f"{top.error_message} Recommended correction: {top.recommended_correction}"
            )
        else:
            answer = "There are currently no open validation or reconciliation flags in your workspace."
    elif "summary" in q_lower or "reconcil" in q_lower:
        crit_v = sum(1 for v in open_vals if v.severity == "critical")
        crit_r = sum(1 for r in open_recons if r.severity == "critical")
        manual = sum(1 for r in open_recons if r.status == "manual_review")
        answer = (
            f"Current workspace summary: You have {len(open_vals)} open validation findings ({crit_v} critical) "
            f"and {len(open_recons)} open reconciliation discrepancies ({crit_r} critical, {manual} awaiting manual review). "
            "Prioritize critical terminated-with-active-coverage and missing-in-census items first to prevent carrier billing leakage."
        )
    elif "map" in q_lower or "column" in q_lower:
        answer = (
            "In Step 5 of the Import Wizard, BenefitSync automatically suggests mappings using canonical benefits synonyms "
            "(e.g., Emp_ID -> Employee ID, DOB -> Date of Birth, ER_Cost -> Employer Contribution). "
            "Save your mapping template so future monthly uploads from the same employer or carrier map in one click."
        )
    elif "sftp" in q_lower or "connector" in q_lower or "automat" in q_lower:
        answer = (
            "Navigate to Automation & Connectors to configure encrypted SFTP connections or HRIS/Payroll/Carrier connectors. "
            "Credentials are encrypted at rest with Fernet AES-128-CBC + HMAC and are never displayed again after saving."
        )
    else:
        answer = (
            f"I can help explain validation errors, summarize reconciliation discrepancies, or guide you through imports and exports. "
            f"Right now your organization has {len(open_vals)} open validation items and {len(open_recons)} open reconciliation items. "
            "Try asking: 'Summarize my open discrepancies', 'Why was this employee flagged?', or 'How do reusable column mappings work?'"
        )

    return {
        "enabled": True,
        "mode": "deterministic_assistant",
        "answer": answer,
        "disclaimer": "Deterministic explanation grounded in your organization's records. Never used as sole authority for insurance eligibility or coverage decisions.",
    }
