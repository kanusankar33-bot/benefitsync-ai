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
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class ImportJob(Base):
    __tablename__ = "imports"
    __table_args__ = (
        Index("ix_imports_org_employer", "organization_id", "employer_group_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    employer_group_id = Column(UUID(as_uuid=True), ForeignKey("employer_groups.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    report_type = Column(String(64), nullable=False)  # employee_census, benefits_enrollment, medical, dental, etc.
    source_type = Column(String(32), nullable=False, default="upload")  # upload, sftp, connector
    status = Column(String(32), nullable=False, default="uploaded")  # uploaded, mapped, validated, approved, failed
    version = Column(Integer, nullable=False, default=1)
    total_rows = Column(Integer, nullable=False, default=0)
    valid_rows = Column(Integer, nullable=False, default=0)
    error_count = Column(Integer, nullable=False, default=0)
    critical_count = Column(Integer, nullable=False, default=0)
    column_mapping = Column(JSON, nullable=False, default=dict)
    detected_columns = Column(JSON, nullable=False, default=list)
    preview_rows = Column(JSON, nullable=False, default=list)
    parsed_records = Column(JSON, nullable=False, default=list)
    error_summary = Column(Text, nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    files = relationship("ImportFile", back_populates="import_job", cascade="all, delete-orphan")


class ImportFile(Base):
    __tablename__ = "import_files"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    import_id = Column(UUID(as_uuid=True), ForeignKey("imports.id", ondelete="CASCADE"), nullable=False, index=True)
    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(255), nullable=False)
    file_size_bytes = Column(Integer, nullable=False, default=0)
    content_type = Column(String(128), nullable=True)
    sha256_hash = Column(String(64), nullable=False)
    scan_status = Column(String(32), nullable=False, default="clean")  # clean, quarantined, failed
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    import_job = relationship("ImportJob", back_populates="files")


class ImportColumnMapping(Base):
    __tablename__ = "import_column_mappings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    employer_group_id = Column(UUID(as_uuid=True), ForeignKey("employer_groups.id", ondelete="SET NULL"), nullable=True)
    name = Column(String(150), nullable=False)
    report_type = Column(String(64), nullable=False)
    mapping_json = Column(JSON, nullable=False, default=dict)
    is_default = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
