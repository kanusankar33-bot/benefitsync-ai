import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class ReconciliationJob(Base):
    __tablename__ = "reconciliation_jobs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    employer_group_id = Column(UUID(as_uuid=True), ForeignKey("employer_groups.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    name = Column(String(200), nullable=False)
    source_a_type = Column(String(64), nullable=False)  # employee_census, import
    source_b_type = Column(String(64), nullable=False)  # benefits_enrollment, import, carrier_eligibility, payroll_deduction
    source_a_import_id = Column(UUID(as_uuid=True), ForeignKey("imports.id", ondelete="SET NULL"), nullable=True)
    source_b_import_id = Column(UUID(as_uuid=True), ForeignKey("imports.id", ondelete="SET NULL"), nullable=True)
    status = Column(String(32), nullable=False, default="completed")  # pending, running, completed, failed
    total_records_processed = Column(Integer, nullable=False, default=0)
    matched_records = Column(Integer, nullable=False, default=0)
    unmatched_records = Column(Integer, nullable=False, default=0)
    discrepancy_count = Column(Integer, nullable=False, default=0)
    critical_errors = Column(Integer, nullable=False, default=0)
    manual_review_count = Column(Integer, nullable=False, default=0)
    summary_json = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)


class ReconciliationResult(Base):
    __tablename__ = "reconciliation_results"
    __table_args__ = (
        Index("ix_recon_results_job_status", "reconciliation_job_id", "status"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    employer_group_id = Column(UUID(as_uuid=True), ForeignKey("employer_groups.id", ondelete="CASCADE"), nullable=False, index=True)
    reconciliation_job_id = Column(UUID(as_uuid=True), ForeignKey("reconciliation_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    discrepancy_type = Column(String(64), nullable=False)
    # missing_in_census, missing_in_enrollment, employee_id_mismatch, coverage_mismatch,
    # effective_date_mismatch, tier_mismatch, contribution_discrepancy, terminated_active_coverage,
    # duplicate_record, uncertain_match
    severity = Column(String(24), nullable=False, default="high")
    match_strategy = Column(String(64), nullable=True)  # employee_id, external_id, email, name_dob, unmatched
    match_confidence = Column(Numeric(5, 2), nullable=True)
    employee_code = Column(String(64), nullable=True)
    source_a_file = Column(String(255), nullable=True)
    source_a_ref = Column(String(128), nullable=True)
    source_b_file = Column(String(255), nullable=True)
    source_b_ref = Column(String(128), nullable=True)
    details = Column(Text, nullable=False)
    recommended_action = Column(Text, nullable=False)
    diff_payload = Column(JSON, nullable=False, default=dict)
    status = Column(String(32), nullable=False, default="open")  # open, manual_review, resolved, ignored
    resolution_notes = Column(Text, nullable=True)
    resolved_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
