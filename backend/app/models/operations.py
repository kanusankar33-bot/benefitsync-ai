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


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_org_created", "organization_id", "created_at"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action = Column(String(100), nullable=False, index=True)
    resource_type = Column(String(64), nullable=False)
    resource_id = Column(String(128), nullable=True)
    ip_address = Column(String(64), nullable=True)
    status = Column(String(32), nullable=False, default="success")  # success, failure, warning
    metadata_json = Column(JSON, nullable=False, default=dict)  # Never store raw PII here
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    category = Column(String(64), nullable=False)  # import_complete, critical_error, reconciliation, billing, system
    severity = Column(String(24), nullable=False, default="info")  # info, warning, critical
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    channel = Column(String(32), nullable=False, default="in_app")  # in_app, email
    delivery_status = Column(String(32), nullable=False, default="delivered")
    is_read = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class SFTPConnection(Base):
    __tablename__ = "sftp_connections"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    employer_group_id = Column(UUID(as_uuid=True), ForeignKey("employer_groups.id", ondelete="SET NULL"), nullable=True)
    name = Column(String(150), nullable=False)
    host = Column(String(255), nullable=False)
    port = Column(Integer, nullable=False, default=22)
    username = Column(String(150), nullable=False)
    password_encrypted = Column(Text, nullable=True)
    private_key_encrypted = Column(Text, nullable=True)
    remote_directory = Column(String(255), nullable=False, default="/")
    file_pattern = Column(String(120), nullable=False, default="*.csv")
    report_type = Column(String(64), nullable=False, default="employee_census")
    is_active = Column(Boolean, nullable=False, default=True)
    last_tested_at = Column(DateTime(timezone=True), nullable=True)
    last_test_status = Column(String(32), nullable=True)
    last_sync_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class DataConnector(Base):
    """Strategic central data integration layer for SFTP, Payroll, HRIS, Carriers, and Enrollment systems."""
    __tablename__ = "data_connectors"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    employer_group_id = Column(UUID(as_uuid=True), ForeignKey("employer_groups.id", ondelete="SET NULL"), nullable=True)
    name = Column(String(150), nullable=False)
    connector_type = Column(String(32), nullable=False)  # sftp, payroll, hris, carrier, enrollment_platform
    provider = Column(String(64), nullable=False)  # adp, gusto, workday, employee_navigator, ease, bswift, bcbs, uhc, custom_sftp
    direction = Column(String(16), nullable=False, default="inbound")  # inbound, outbound, bidirectional
    config_json = Column(JSON, nullable=False, default=dict)  # Non-secret config (endpoints, schedules, mapping_id)
    credentials_encrypted = Column(Text, nullable=True)
    status = Column(String(32), nullable=False, default="configured")  # configured, active, error, paused
    last_sync_at = Column(DateTime(timezone=True), nullable=True)
    last_sync_summary = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class ScheduledJob(Base):
    __tablename__ = "scheduled_jobs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    employer_group_id = Column(UUID(as_uuid=True), ForeignKey("employer_groups.id", ondelete="SET NULL"), nullable=True)
    name = Column(String(150), nullable=False)
    job_type = Column(String(64), nullable=False)  # sftp_import, validation_sweep, reconciliation_run, weekly_digest
    cron_schedule = Column(String(64), nullable=False, default="0 6 * * 1")
    config_json = Column(JSON, nullable=False, default=dict)
    is_enabled = Column(Boolean, nullable=False, default=True)
    status = Column(String(32), nullable=False, default="idle")  # idle, running, completed, failed
    retry_count = Column(Integer, nullable=False, default=0)
    max_retries = Column(Integer, nullable=False, default=3)
    last_run_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(Text, nullable=True)
    next_run_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class SupportTicket(Base):
    __tablename__ = "support_tickets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    subject = Column(String(255), nullable=False)
    category = Column(String(64), nullable=False, default="general")  # billing, security, data_loss, technical, general
    priority = Column(String(24), nullable=False, default="medium")  # low, medium, high, urgent
    status = Column(String(32), nullable=False, default="open")  # open, in_progress, escalated, resolved, closed
    requires_human_escalation = Column(Boolean, nullable=False, default=False)
    description = Column(Text, nullable=False)
    admin_response = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class FeatureFlag(Base):
    __tablename__ = "feature_flags"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    key = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(150), nullable=False)
    description = Column(Text, nullable=True)
    is_enabled = Column(Boolean, nullable=False, default=True)
    rollout_percentage = Column(Integer, nullable=False, default=100)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class LeadCapture(Base):
    __tablename__ = "leads"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_type = Column(String(32), nullable=False, default="demo")  # demo, contact, newsletter
    full_name = Column(String(150), nullable=False)
    email = Column(String(255), nullable=False, index=True)
    company_name = Column(String(200), nullable=True)
    employer_groups_managed = Column(String(64), nullable=True)
    message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
