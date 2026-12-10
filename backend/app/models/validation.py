import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class ValidationRule(Base):
    __tablename__ = "validation_rules"
    __table_args__ = (
        Index("ix_val_rules_org_code", "organization_id", "rule_code"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True, index=True)
    rule_code = Column(String(64), nullable=False)
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    category = Column(String(64), nullable=False)
    severity = Column(String(24), nullable=False, default="high")  # critical, high, medium, low, informational
    applicable_report_types = Column(JSON, nullable=False, default=list)
    conditions = Column(JSON, nullable=False, default=dict)
    is_enabled = Column(Boolean, nullable=False, default=True)
    is_system_rule = Column(Boolean, nullable=False, default=True)
    error_message_template = Column(Text, nullable=False)
    recommended_correction = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class ValidationResult(Base):
    __tablename__ = "validation_results"
    __table_args__ = (
        Index("ix_val_results_org_status", "organization_id", "status", "severity"),
        Index("ix_val_results_import", "import_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    employer_group_id = Column(UUID(as_uuid=True), ForeignKey("employer_groups.id", ondelete="CASCADE"), nullable=False, index=True)
    import_id = Column(UUID(as_uuid=True), ForeignKey("imports.id", ondelete="CASCADE"), nullable=True, index=True)
    rule_code = Column(String(64), nullable=False)
    rule_name = Column(String(200), nullable=False)
    category = Column(String(64), nullable=False)
    severity = Column(String(24), nullable=False)
    row_number = Column(Integer, nullable=True)
    employee_code = Column(String(64), nullable=True)
    field_name = Column(String(100), nullable=True)
    observed_value = Column(String(255), nullable=True)
    error_message = Column(Text, nullable=False)
    recommended_correction = Column(Text, nullable=False)
    source_file = Column(String(255), nullable=True)
    status = Column(String(32), nullable=False, default="open")  # open, resolved, ignored
    resolution_notes = Column(Text, nullable=True)
    resolved_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
