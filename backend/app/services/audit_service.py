from typing import Any, Dict, Optional
from uuid import UUID
from sqlalchemy.orm import Session

from app.models.operations import AuditLog

# Strip keys that might accidentally hold PII
PII_DENY_KEYS = {
    "first_name",
    "last_name",
    "date_of_birth",
    "dob",
    "ssn",
    "social_security_number",
    "tax_id",
    "password",
    "password_hash",
    "secret",
    "mfa_secret",
    "salary",
}


def _sanitize_metadata(meta: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not meta:
        return {}
    clean: Dict[str, Any] = {}
    for k, v in meta.items():
        if k.lower() in PII_DENY_KEYS:
            clean[k] = "[REDACTED]"
        elif isinstance(v, dict):
            clean[k] = _sanitize_metadata(v)
        else:
            clean[k] = v
    return clean


def log_audit_event(
    db: Session,
    action: str,
    resource_type: str,
    organization_id: Optional[UUID] = None,
    user_id: Optional[UUID] = None,
    resource_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    status: str = "success",
    metadata: Optional[Dict[str, Any]] = None,
) -> AuditLog:
    entry = AuditLog(
        organization_id=organization_id,
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id else None,
        ip_address=ip_address,
        status=status,
        metadata_json=_sanitize_metadata(metadata),
    )
    db.add(entry)
    db.flush()
    return entry
