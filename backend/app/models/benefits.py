import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    Date,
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
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class EmployerGroup(Base):
    __tablename__ = "employer_groups"
    __table_args__ = (
        Index("ix_employer_groups_org_code", "organization_id", "employer_code"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    employer_code = Column(String(64), nullable=False)
    tax_id_encrypted = Column(Text, nullable=True)
    tax_id_last4 = Column(String(4), nullable=True)
    address_line1 = Column(String(255), nullable=True)
    city = Column(String(100), nullable=True)
    state = Column(String(50), nullable=True)
    postal_code = Column(String(20), nullable=True)
    contact_name = Column(String(150), nullable=True)
    contact_email = Column(String(255), nullable=True)
    contact_phone = Column(String(50), nullable=True)
    expected_employee_count = Column(Integer, nullable=False, default=0)
    renewal_date = Column(Date, nullable=True)
    status = Column(String(32), nullable=False, default="active")  # active, inactive
    assigned_admin_ids = Column(JSON, nullable=False, default=list)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    employees = relationship("Employee", back_populates="employer_group", cascade="all, delete-orphan")
    benefit_plans = relationship("BenefitPlan", back_populates="employer_group", cascade="all, delete-orphan")
    enrollments = relationship("BenefitEnrollment", back_populates="employer_group", cascade="all, delete-orphan")


class Carrier(Base):
    __tablename__ = "carriers"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    carrier_code = Column(String(64), nullable=True)
    portal_url = Column(String(255), nullable=True)
    contact_email = Column(String(255), nullable=True)
    supported_categories = Column(JSON, nullable=False, default=list)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class BenefitPlan(Base):
    __tablename__ = "benefit_plans"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    employer_group_id = Column(UUID(as_uuid=True), ForeignKey("employer_groups.id", ondelete="CASCADE"), nullable=False, index=True)
    carrier_id = Column(UUID(as_uuid=True), ForeignKey("carriers.id", ondelete="SET NULL"), nullable=True)
    carrier_name = Column(String(255), nullable=True)
    benefit_category = Column(String(64), nullable=False, index=True)
    plan_name = Column(String(255), nullable=False)
    plan_code = Column(String(64), nullable=True)
    effective_date = Column(Date, nullable=True)
    renewal_date = Column(Date, nullable=True)
    employer_contribution_default = Column(Numeric(12, 2), nullable=True)
    allowed_tiers = Column(JSON, nullable=False, default=lambda: ["EE", "ES", "EC", "FAM"])
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    employer_group = relationship("EmployerGroup", back_populates="benefit_plans")


class Employee(Base):
    __tablename__ = "employees"
    __table_args__ = (
        Index("ix_employees_org_emp_id", "organization_id", "employer_group_id", "employee_code"),
        Index("ix_employees_org_email", "organization_id", "work_email"),
        Index("ix_employees_org_name_dob", "organization_id", "last_name", "first_name", "date_of_birth"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    employer_group_id = Column(UUID(as_uuid=True), ForeignKey("employer_groups.id", ondelete="CASCADE"), nullable=False, index=True)
    employee_code = Column(String(64), nullable=False)  # Employer-specific Employee ID
    external_id = Column(String(128), nullable=True, index=True)
    first_name = Column(String(100), nullable=False)
    middle_name = Column(String(100), nullable=True)
    last_name = Column(String(100), nullable=False)
    date_of_birth = Column(Date, nullable=True)
    employment_status = Column(String(32), nullable=False, default="active")  # active, terminated, leave, cobra, pending
    hire_date = Column(Date, nullable=True)
    termination_date = Column(Date, nullable=True)
    work_email = Column(String(255), nullable=True)
    personal_email = Column(String(255), nullable=True)
    phone_number = Column(String(50), nullable=True)
    department = Column(String(120), nullable=True)
    job_title = Column(String(120), nullable=True)
    location = Column(String(120), nullable=True)
    salary = Column(Numeric(12, 2), nullable=True)
    employment_classification = Column(String(64), nullable=True)  # full_time, part_time, contractor, executive
    work_hours = Column(Numeric(5, 2), nullable=True)
    eligibility_date = Column(Date, nullable=True)
    source_import_id = Column(UUID(as_uuid=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    employer_group = relationship("EmployerGroup", back_populates="employees")
    dependents = relationship("Dependent", back_populates="employee", cascade="all, delete-orphan")
    enrollments = relationship("BenefitEnrollment", back_populates="employee", cascade="all, delete-orphan")


class Dependent(Base):
    __tablename__ = "dependents"
    __table_args__ = (
        Index("ix_dependents_org_emp", "organization_id", "employee_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    employer_group_id = Column(UUID(as_uuid=True), ForeignKey("employer_groups.id", ondelete="CASCADE"), nullable=False, index=True)
    employee_id = Column(UUID(as_uuid=True), ForeignKey("employees.id", ondelete="CASCADE"), nullable=True, index=True)
    employee_code_ref = Column(String(64), nullable=True)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    relationship_type = Column(String(50), nullable=False)  # spouse, child, domestic_partner
    date_of_birth = Column(Date, nullable=True)
    is_covered = Column(Boolean, nullable=False, default=True)
    source_import_id = Column(UUID(as_uuid=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    employee = relationship("Employee", back_populates="dependents")


class BenefitEnrollment(Base):
    __tablename__ = "benefit_enrollments"
    __table_args__ = (
        Index("ix_enrollments_org_emp_cat", "organization_id", "employer_group_id", "employee_code", "benefit_category"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    employer_group_id = Column(UUID(as_uuid=True), ForeignKey("employer_groups.id", ondelete="CASCADE"), nullable=False, index=True)
    employee_id = Column(UUID(as_uuid=True), ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True)
    employee_code = Column(String(64), nullable=False)
    benefit_plan_id = Column(UUID(as_uuid=True), ForeignKey("benefit_plans.id", ondelete="SET NULL"), nullable=True)
    benefit_category = Column(String(64), nullable=False, index=True)
    plan_name = Column(String(255), nullable=False)
    coverage_tier = Column(String(64), nullable=True)  # EE, ES, EC, FAM, Waived
    coverage_amount = Column(Numeric(12, 2), nullable=True)
    employee_contribution = Column(Numeric(12, 2), nullable=True)
    employer_contribution = Column(Numeric(12, 2), nullable=True)
    effective_date = Column(Date, nullable=True)
    termination_date = Column(Date, nullable=True)
    enrollment_status = Column(String(32), nullable=False, default="active")  # active, waived, terminated, pending, cobra
    carrier_name = Column(String(255), nullable=True)
    source_file_name = Column(String(255), nullable=True)
    source_import_id = Column(UUID(as_uuid=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    employer_group = relationship("EmployerGroup", back_populates="enrollments")
    employee = relationship("Employee", back_populates="enrollments")
