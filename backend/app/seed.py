"""Seed BenefitSync AI with 100% synthetic fictional data for demo and testing."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from app.core.permissions import ROLE_AGENCY_OWNER, ROLE_BENEFITS_MANAGER, ROLE_DATA_ANALYST
from app.core.security import encrypt_value, hash_password
from app.database import SessionLocal
from app.models.benefits import BenefitEnrollment, BenefitPlan, Carrier, Dependent, Employee, EmployerGroup
from app.models.imports import ImportColumnMapping, ImportFile, ImportJob
from app.models.operations import DataConnector, FeatureFlag, ScheduledJob, SFTPConnection
from app.models.organization import Organization, OrganizationMember, Role, User
from app.services.audit_service import log_audit_event
from app.services.billing_service import apply_plan_to_subscription, create_default_subscription, refresh_subscription_usage
from app.services.reconciliation_engine import run_reconciliation
from app.services.sftp_service import create_notification
from app.services.validation_engine import ensure_system_rules, run_validation


def seed_database():
    db = SessionLocal()
    try:
        ensure_system_rules(db)

        # Seed roles table
        role_defs = [
            ("platform_super_admin", "Platform Super Admin", "Full platform administration access"),
            ("agency_owner", "Agency Owner", "Full agency workspace and billing control"),
            ("agency_admin", "Agency Administrator", "Manage employer groups, team, and validation rules"),
            ("benefits_manager", "Benefits Manager", "Manage employers, census, enrollments, and imports"),
            ("data_analyst", "Data Analyst", "Run validations, reconciliations, and export reports"),
            ("read_only", "Read-Only User", "View dashboards and reports without making changes"),
        ]
        for rname, dname, desc in role_defs:
            if not db.query(Role).filter(Role.name == rname).first():
                db.add(Role(name=rname, display_name=dname, description=desc))

        # Seed platform feature flags
        flag_defs = [
            ("ai_assistant", "BenefitSync AI Assistant", "Enable contextual discrepancy explanations and mapping suggestions", True),
            ("sftp_connector_hub", "Data Connectors & SFTP Hub", "Enable SFTP, HRIS, Payroll, and Carrier connector management", True),
            ("custom_validation_rules", "Custom Validation Rules", "Allow Agency Plus tenants to author custom validation rules", True),
            ("pdf_executive_reports", "PDF Report Exports", "Enable branded PDF export generation", True),
        ]
        for key, name, desc, enabled in flag_defs:
            if not db.query(FeatureFlag).filter(FeatureFlag.key == key).first():
                db.add(FeatureFlag(key=key, name=name, description=desc, is_enabled=enabled, rollout_percentage=100))

        # Check if primary demo user already exists
        if db.query(User).filter(User.email == "admin@benefitsync.ai").first():
            db.commit()
            print("Database already seeded.")
            return

        # 1. Super Admin + Primary Demo Agency (Meridian Benefits Partners - Agency Plus)
        admin_user = User(
            email="admin@benefitsync.ai",
            password_hash=hash_password("AdminPass123!"),
            first_name="Elena",
            last_name="Vance",
            job_title="Managing Principal",
            is_email_verified=True,
            is_super_admin=True,
        )
        db.add(admin_user)
        db.flush()

        meridian = Organization(
            name="Meridian Benefits Partners",
            slug="meridian-benefits",
            status="active",
            contact_email="admin@benefitsync.ai",
            phone="(312) 555-0190",
            website="https://meridianbenefits.example",
            ai_enabled=True,
            onboarding_completed=True,
        )
        db.add(meridian)
        db.flush()

        db.add(OrganizationMember(organization_id=meridian.id, user_id=admin_user.id, role=ROLE_AGENCY_OWNER, status="active"))

        analyst_user = User(
            email="marcus@meridianbenefits.example",
            password_hash=hash_password("AnalystPass123!"),
            first_name="Marcus",
            last_name="Chen",
            job_title="Senior Benefits Analyst",
            is_email_verified=True,
        )
        db.add(analyst_user)
        db.flush()
        db.add(OrganizationMember(organization_id=meridian.id, user_id=analyst_user.id, role=ROLE_DATA_ANALYST, status="active"))

        sub_m = create_default_subscription(db, meridian.id, plan_tier="agency_plus")
        apply_plan_to_subscription(db, sub_m, "agency_plus", "monthly", status="active")

        # 2. Second Demo Agency (Summit Group Advisors - Professional)
        sarah = User(
            email="sarah@summitadvisors.example",
            password_hash=hash_password("AgencyPass123!"),
            first_name="Sarah",
            last_name="Jenkins",
            job_title="Agency Director",
            is_email_verified=True,
        )
        db.add(sarah)
        db.flush()

        summit = Organization(
            name="Summit Group Advisors",
            slug="summit-advisors",
            status="active",
            contact_email="sarah@summitadvisors.example",
            ai_enabled=True,
            onboarding_completed=True,
        )
        db.add(summit)
        db.flush()
        db.add(OrganizationMember(organization_id=summit.id, user_id=sarah.id, role=ROLE_AGENCY_OWNER, status="active"))
        sub_s = create_default_subscription(db, summit.id, plan_tier="professional")
        apply_plan_to_subscription(db, sub_s, "professional", "monthly", status="active")

        # 3. Third Demo Agency (Harbor Benefits Group - Starter Trial)
        david = User(
            email="david@harborbenefits.example",
            password_hash=hash_password("TrialPass123!"),
            first_name="David",
            last_name="Okafor",
            job_title="Founder",
            is_email_verified=True,
        )
        db.add(david)
        db.flush()
        harbor = Organization(
            name="Harbor Benefits Group",
            slug="harbor-benefits",
            status="active",
            contact_email="david@harborbenefits.example",
            ai_enabled=True,
            onboarding_completed=False,
        )
        db.add(harbor)
        db.flush()
        db.add(OrganizationMember(organization_id=harbor.id, user_id=david.id, role=ROLE_AGENCY_OWNER, status="active"))
        create_default_subscription(db, harbor.id, plan_tier="starter", trial_days=14)

        # Carriers for Meridian
        bcbs = Carrier(organization_id=meridian.id, name="BlueCross Shield", carrier_code="BCBS", supported_categories=["medical", "dental", "vision"])
        metlife = Carrier(organization_id=meridian.id, name="MetLife Group", carrier_code="METL", supported_categories=["basic_life", "supplemental_life", "short_term_disability", "long_term_disability"])
        db.add_all([bcbs, metlife])
        db.flush()

        # Employer Groups for Meridian
        apex = EmployerGroup(
            organization_id=meridian.id,
            name="Apex Manufacturing Corp",
            employer_code="APEX-001",
            tax_id_encrypted=encrypt_value("12-3456789"),
            tax_id_last4="6789",
            address_line1="400 Industrial Pkwy",
            city="Chicago",
            state="IL",
            postal_code="60607",
            contact_name="Linda Morales",
            contact_email="lmorales@apexmfg.example",
            contact_phone="(312) 555-0144",
            expected_employee_count=145,
            renewal_date=date(2027, 1, 1),
            status="active",
        )
        northstar = EmployerGroup(
            organization_id=meridian.id,
            name="Northstar Logistics LLC",
            employer_code="NSTAR-002",
            tax_id_encrypted=encrypt_value("98-7654321"),
            tax_id_last4="4321",
            address_line1="1200 Freight Way",
            city="Columbus",
            state="OH",
            postal_code="43215",
            contact_name="Greg Alvarez",
            contact_email="galvarez@northstarlog.example",
            expected_employee_count=88,
            renewal_date=date(2027, 4, 1),
            status="active",
        )
        clinic = EmployerGroup(
            organization_id=meridian.id,
            name="Harborview Health Clinic",
            employer_code="HARB-003",
            tax_id_encrypted=encrypt_value("45-1122334"),
            tax_id_last4="2334",
            address_line1="88 Lakeshore Dr",
            city="Milwaukee",
            state="WI",
            postal_code="53202",
            contact_name="Dr. Priya Nair",
            contact_email="pnair@harborclinic.example",
            expected_employee_count=62,
            renewal_date=date(2027, 7, 1),
            status="active",
        )
        db.add_all([apex, northstar, clinic])
        db.flush()

        # Benefit Plans for Apex
        plan_med = BenefitPlan(
            organization_id=meridian.id,
            employer_group_id=apex.id,
            carrier_id=bcbs.id,
            carrier_name="BlueCross Shield",
            benefit_category="medical",
            plan_name="BlueCross PPO Gold 1500",
            plan_code="PPO-G1500",
            effective_date=date(2026, 1, 1),
            renewal_date=date(2027, 1, 1),
            employer_contribution_default=Decimal("520.00"),
        )
        plan_den = BenefitPlan(
            organization_id=meridian.id,
            employer_group_id=apex.id,
            carrier_id=bcbs.id,
            carrier_name="BlueCross Shield",
            benefit_category="dental",
            plan_name="BlueCross Dental Premier",
            plan_code="DEN-PREM",
            effective_date=date(2026, 1, 1),
            renewal_date=date(2027, 1, 1),
            employer_contribution_default=Decimal("45.00"),
        )
        plan_life = BenefitPlan(
            organization_id=meridian.id,
            employer_group_id=apex.id,
            carrier_id=metlife.id,
            carrier_name="MetLife Group",
            benefit_category="basic_life",
            plan_name="MetLife Basic Life 50K",
            plan_code="LIFE-50K",
            effective_date=date(2026, 1, 1),
            renewal_date=date(2027, 1, 1),
            employer_contribution_default=Decimal("18.00"),
        )
        db.add_all([plan_med, plan_den, plan_life])
        db.flush()

        # Synthetic Employees for Apex Manufacturing
        synthetic_emps = [
            ("EMP-1001", "Jordan", "Rivera", date(1988, 4, 12), "active", date(2022, 3, 1), None, "jordan.rivera@apexmfg.example", "Operations", "Plant Manager", Decimal("94000")),
            ("EMP-1002", "Morgan", "Patel", date(1991, 9, 23), "active", date(2023, 6, 15), None, "morgan.patel@apexmfg.example", "Finance", "Controller", Decimal("108000")),
            ("EMP-1003", "Casey", "Kim", date(1985, 11, 5), "terminated", date(2021, 1, 10), date(2026, 9, 30), "casey.kim@apexmfg.example", "Sales", "Account Executive", Decimal("79000")),
            ("EMP-1004", "Taylor", "Brooks", date(1994, 2, 19), "active", date(2024, 2, 1), None, "taylor.brooks@apexmfg.example", "Engineering", "QA Lead", Decimal("86000")),
            ("EMP-1005", "Avery", "Nguyen", date(1987, 7, 14), "active", date(2020, 8, 12), None, "avery.nguyen@apexmfg.example", "HR", "HR Business Partner", Decimal("82000")),
            ("EMP-1006", "Quinn", "Sullivan", date(1992, 12, 3), "active", date(2025, 1, 6), None, "quinn.sullivan@apexmfg.example", "Operations", "Shift Supervisor", Decimal("72000")),
        ]
        emp_objs = {}
        for code, fn, ln, dob, st, hd, td, em, dept, title, sal in synthetic_emps:
            e = Employee(
                organization_id=meridian.id,
                employer_group_id=apex.id,
                employee_code=code,
                first_name=fn,
                last_name=ln,
                date_of_birth=dob,
                employment_status=st,
                hire_date=hd,
                termination_date=td,
                work_email=em,
                department=dept,
                job_title=title,
                salary=sal,
                employment_classification="full_time",
                work_hours=Decimal("40.0"),
            )
            db.add(e)
            emp_objs[code] = e
        db.flush()

        # Dependents
        db.add(Dependent(organization_id=meridian.id, employer_group_id=apex.id, employee_id=emp_objs["EMP-1001"].id, employee_code_ref="EMP-1001", first_name="Jamie", last_name="Rivera", relationship_type="spouse", date_of_birth=date(1989, 6, 18)))
        db.add(Dependent(organization_id=meridian.id, employer_group_id=apex.id, employee_id=emp_objs["EMP-1001"].id, employee_code_ref="EMP-1001", first_name="Leo", last_name="Rivera", relationship_type="child", date_of_birth=date(2019, 3, 10)))

        # Enrollments (including intentional discrepancies for demo!)
        enr_rows = [
            ("EMP-1001", emp_objs["EMP-1001"].id, "medical", "BlueCross PPO Gold 1500", "FAM", Decimal("420.00"), Decimal("980.00"), date(2026, 1, 1), "active", "BlueCross Shield"),
            ("EMP-1002", emp_objs["EMP-1002"].id, "medical", "BlueCross PPO Gold 1500", "EE", Decimal("145.00"), Decimal("520.00"), date(2026, 1, 1), "active", "BlueCross Shield"),
            # Terminated employee still holding active medical coverage!
            ("EMP-1003", emp_objs["EMP-1003"].id, "medical", "BlueCross PPO Gold 1500", "ES", Decimal("290.00"), Decimal("710.00"), date(2026, 1, 1), "active", "BlueCross Shield"),
            ("EMP-1004", emp_objs["EMP-1004"].id, "medical", "BlueCross PPO Gold 1500", "EE", Decimal("145.00"), Decimal("520.00"), date(2026, 1, 1), "active", "BlueCross Shield"),
            ("EMP-1005", emp_objs["EMP-1005"].id, "dental", "BlueCross Dental Premier", "EE", Decimal("15.00"), Decimal("45.00"), date(2026, 1, 1), "active", "BlueCross Shield"),
            # Employee in enrollment not present in census!
            ("EMP-9988", None, "medical", "BlueCross PPO Gold 1500", "EE", Decimal("145.00"), Decimal("520.00"), date(2026, 1, 1), "active", "BlueCross Shield"),
        ]
        for code, eid, cat, pname, tier, ee_c, er_c, eff, st, carrier in enr_rows:
            db.add(
                BenefitEnrollment(
                    organization_id=meridian.id,
                    employer_group_id=apex.id,
                    employee_id=eid,
                    employee_code=code,
                    benefit_category=cat,
                    plan_name=pname,
                    coverage_tier=tier,
                    employee_contribution=ee_c,
                    employer_contribution=er_c,
                    effective_date=eff,
                    enrollment_status=st,
                    carrier_name=carrier,
                    source_file_name="apex_bcbs_enrollment_nov2026.csv",
                )
            )
        db.flush()

        # Sample Import Job + Validation Results for Apex
        sample_imp = ImportJob(
            organization_id=meridian.id,
            employer_group_id=apex.id,
            created_by_id=admin_user.id,
            report_type="benefits_enrollment",
            source_type="upload",
            status="approved",
            version=1,
            total_rows=6,
            valid_rows=4,
            error_count=2,
            critical_count=1,
            detected_columns=["Employee ID", "Benefit Category", "Plan Name", "Coverage Tier", "Employee Contribution", "Employer Contribution", "Effective Date", "Enrollment Status"],
            column_mapping={"Employee ID": "employee_code", "Benefit Category": "benefit_category", "Plan Name": "plan_name", "Coverage Tier": "coverage_tier", "Employee Contribution": "employee_contribution", "Employer Contribution": "employer_contribution", "Effective Date": "effective_date", "Enrollment Status": "enrollment_status"},
            approved_at=datetime.now(timezone.utc) - timedelta(days=2),
        )
        db.add(sample_imp)
        db.flush()
        db.add(
            ImportFile(
                organization_id=meridian.id,
                import_id=sample_imp.id,
                original_filename="apex_bcbs_enrollment_nov2026.csv",
                stored_filename="seed_apex_bcbs.csv",
                file_size_bytes=2048,
                content_type="text/csv",
                sha256_hash="0" * 64,
                scan_status="clean",
            )
        )

        # Run real validation engine on enrollment rows to populate genuine ValidationResult rows
        mapped_for_val = [
            {"_row_number": 2, "employee_code": "EMP-1001", "benefit_category": "medical", "plan_name": "BlueCross PPO Gold 1500", "coverage_tier": "FAM", "employer_contribution": "980.00", "effective_date": "2026-01-01", "enrollment_status": "active"},
            {"_row_number": 3, "employee_code": "EMP-1003", "benefit_category": "medical", "plan_name": "BlueCross PPO Gold 1500", "coverage_tier": "ES", "employer_contribution": "710.00", "effective_date": "2026-01-01", "enrollment_status": "active"},
            {"_row_number": 4, "employee_code": "EMP-9988", "benefit_category": "medical", "plan_name": "BlueCross PPO Gold 1500", "coverage_tier": "EE", "employer_contribution": "520.00", "effective_date": "2026-01-01", "enrollment_status": "active"},
        ]
        run_validation(db, meridian.id, apex, "benefits_enrollment", mapped_for_val, import_id=sample_imp.id, source_file="apex_bcbs_enrollment_nov2026.csv")

        # Run real reconciliation engine for Apex!
        run_reconciliation(db, meridian.id, apex, admin_user.id, "December 2026 Census vs Carrier Enrollment Audit")

        # Reusable Column Mapping Template
        db.add(
            ImportColumnMapping(
                organization_id=meridian.id,
                employer_group_id=apex.id,
                name="ADP Workforce Now Standard Census",
                report_type="employee_census",
                mapping_json={
                    "Employee ID": "employee_code",
                    "First Name": "first_name",
                    "Last Name": "last_name",
                    "DOB": "date_of_birth",
                    "Status": "employment_status",
                    "Hire Date": "hire_date",
                    "Work Email": "work_email",
                },
                is_default=True,
            )
        )

        # SFTP Connection + Strategic Data Connectors + Scheduled Job
        db.add(
            SFTPConnection(
                organization_id=meridian.id,
                employer_group_id=apex.id,
                name="BlueCross Carrier Eligibility SFTP",
                host="sftp.carrier-sandbox.example",
                port=22,
                username="meridian_edi_svc",
                password_encrypted=encrypt_value("synthetic_sftp_pass_only"),
                remote_directory="/outbound/eligibility",
                file_pattern="apex_elig_*.csv",
                report_type="benefits_enrollment",
                is_active=True,
                last_test_status="configured",
            )
        )
        db.add_all([
            DataConnector(organization_id=meridian.id, employer_group_id=apex.id, name="ADP Workforce Now Payroll Feed", connector_type="payroll", provider="adp", direction="inbound", status="active", config_json={"sync_frequency": "weekly", "format": "csv"}),
            DataConnector(organization_id=meridian.id, employer_group_id=apex.id, name="Employee Navigator Enrollment Sync", connector_type="enrollment_platform", provider="employee_navigator", direction="bidirectional", status="configured", config_json={"sync_frequency": "daily"}),
            DataConnector(organization_id=meridian.id, employer_group_id=northstar.id, name="BlueCross 834/CSV Carrier Feed", connector_type="carrier", provider="bcbs", direction="outbound", status="configured", config_json={"carrier_code": "BCBS"}),
        ])
        db.add(
            ScheduledJob(
                organization_id=meridian.id,
                employer_group_id=apex.id,
                name="Weekly Monday Census Reconciliation",
                job_type="reconciliation_run",
                cron_schedule="0 6 * * 1",
                is_enabled=True,
                status="completed",
                last_run_at=datetime.now(timezone.utc) - timedelta(hours=12),
            )
        )

        refresh_subscription_usage(db, meridian.id)
        refresh_subscription_usage(db, summit.id)
        create_notification(
            db,
            organization_id=meridian.id,
            category="reconciliation",
            severity="critical",
            title="Apex Manufacturing: 2 critical discrepancies require review",
            message="1 terminated employee holds active medical coverage and 1 enrolled subscriber is missing from census.",
        )
        log_audit_event(db, action="system.demo_seeded", resource_type="organization", organization_id=meridian.id, user_id=admin_user.id)
        db.commit()
        print("Synthetic demo database seeded successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
