import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.benefits import BenefitEnrollment, Dependent, Employee, EmployerGroup
from app.models.validation import ValidationResult, ValidationRule

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
VALID_COVERAGE_TIERS = {
    "EE", "ES", "EC", "FAM", "EO", "E1", "EF",
    "EMPLOYEE", "EMPLOYEE ONLY", "EMPLOYEE + SPOUSE", "EMPLOYEE + CHILD",
    "EMPLOYEE + CHILDREN", "FAMILY", "WAIVED", "DECLINED",
}
VALID_BENEFIT_CATEGORIES = {
    "medical", "dental", "vision", "basic_life", "supplemental_life",
    "short_term_disability", "long_term_disability", "accident",
    "critical_illness", "hospital_indemnity", "cancer_coverage",
    "hsa", "fsa", "dependent_coverage", "employer_contributions", "voluntary_benefits",
}

SYSTEM_VALIDATION_RULES: List[Dict[str, Any]] = [
    {
        "rule_code": "VAL-001",
        "name": "Missing Required Fields",
        "description": "Verifies that required census or enrollment columns contain non-empty values.",
        "category": "missing_required_fields",
        "severity": "high",
        "applicable_report_types": ["employee_census", "benefits_enrollment", "dependent_information", "medical", "dental", "vision", "life_insurance", "disability"],
        "conditions": {"type": "builtin"},
        "error_message_template": "Required field '{field}' is missing or empty.",
        "recommended_correction": "Populate the missing required field from the employer HRIS or payroll export.",
    },
    {
        "rule_code": "VAL-002",
        "name": "Invalid Date Format or Value",
        "description": "Checks that date fields parse to valid calendar dates and logical chronology (e.g., termination >= hire date).",
        "category": "invalid_dates",
        "severity": "high",
        "applicable_report_types": ["employee_census", "benefits_enrollment", "dependent_information", "medical", "dental", "vision"],
        "conditions": {"type": "builtin"},
        "error_message_template": "Invalid date value '{value}' in field '{field}'.",
        "recommended_correction": "Standardize date values to YYYY-MM-DD format and verify date chronology.",
    },
    {
        "rule_code": "VAL-003",
        "name": "Invalid Email Format",
        "description": "Validates work and personal email addresses against RFC-style syntax.",
        "category": "invalid_email_formats",
        "severity": "medium",
        "applicable_report_types": ["employee_census", "benefits_enrollment"],
        "conditions": {"type": "builtin"},
        "error_message_template": "Email address '{value}' is not a valid email format.",
        "recommended_correction": "Correct the malformed email address before carrier or portal submission.",
    },
    {
        "rule_code": "VAL-004",
        "name": "Duplicate Employee Records",
        "description": "Detects duplicate Employee IDs or duplicate Name + DOB combinations within the same upload.",
        "category": "duplicate_employee_records",
        "severity": "critical",
        "applicable_report_types": ["employee_census"],
        "conditions": {"type": "builtin"},
        "error_message_template": "Duplicate employee record detected for Employee ID '{employee_code}'.",
        "recommended_correction": "Consolidate or remove duplicate employee rows before approving the import.",
    },
    {
        "rule_code": "VAL-005",
        "name": "Duplicate Dependent Records",
        "description": "Detects duplicate dependents sharing employee ID, name, and date of birth.",
        "category": "duplicate_dependent_records",
        "severity": "high",
        "applicable_report_types": ["dependent_information"],
        "conditions": {"type": "builtin"},
        "error_message_template": "Duplicate dependent record detected for employee '{employee_code}'.",
        "recommended_correction": "Remove duplicate dependent entries to avoid duplicate carrier billing.",
    },
    {
        "rule_code": "VAL-006",
        "name": "Missing Employee ID",
        "description": "Flags any record missing a primary employer-specific Employee ID.",
        "category": "missing_employee_ids",
        "severity": "critical",
        "applicable_report_types": ["employee_census", "benefits_enrollment", "dependent_information", "medical", "dental", "vision"],
        "conditions": {"type": "builtin"},
        "error_message_template": "Record is missing an Employee ID.",
        "recommended_correction": "Assign the employer's canonical Employee ID from payroll before submitting.",
    },
    {
        "rule_code": "VAL-007",
        "name": "Incorrect Coverage Effective Date",
        "description": "Flags benefit effective dates earlier than the employee's hire date or after termination date.",
        "category": "incorrect_effective_dates",
        "severity": "high",
        "applicable_report_types": ["benefits_enrollment", "medical", "dental", "vision", "life_insurance", "disability"],
        "conditions": {"type": "builtin"},
        "error_message_template": "Coverage effective date ({value}) conflicts with employee hire or termination date.",
        "recommended_correction": "Align coverage effective date with plan eligibility and hire date rules.",
    },
    {
        "rule_code": "VAL-008",
        "name": "Terminated Employee With Active Coverage",
        "description": "Detects employees marked terminated in the census who still have an active benefit enrollment.",
        "category": "terminated_with_active_coverage",
        "severity": "critical",
        "applicable_report_types": ["employee_census", "benefits_enrollment", "medical", "dental", "vision"],
        "conditions": {"type": "builtin"},
        "error_message_template": "Employee '{employee_code}' is terminated but holds active coverage.",
        "recommended_correction": "Terminate carrier coverage or transition the employee to COBRA to prevent premium leakage.",
    },
    {
        "rule_code": "VAL-009",
        "name": "Eligible Employee Missing Benefit Elections",
        "description": "Identifies active full-time employees in census with no active or waived medical election on file.",
        "category": "missing_benefit_elections",
        "severity": "medium",
        "applicable_report_types": ["employee_census"],
        "conditions": {"type": "builtin"},
        "error_message_template": "Active eligible employee '{employee_code}' has no recorded benefit elections.",
        "recommended_correction": "Confirm whether the employee elected or waived coverage and record their election.",
    },
    {
        "rule_code": "VAL-010",
        "name": "Dependent Without Matching Employee",
        "description": "Flags dependent rows referencing an Employee ID not present in the employer's census.",
        "category": "orphan_dependent",
        "severity": "critical",
        "applicable_report_types": ["dependent_information"],
        "conditions": {"type": "builtin"},
        "error_message_template": "Dependent references Employee ID '{employee_code}' which does not exist in census.",
        "recommended_correction": "Verify the subscriber Employee ID or import the employee census first.",
    },
    {
        "rule_code": "VAL-011",
        "name": "Invalid Coverage Tier",
        "description": "Validates coverage tier codes (e.g., EE, ES, EC, FAM, Waived).",
        "category": "invalid_coverage_tiers",
        "severity": "high",
        "applicable_report_types": ["benefits_enrollment", "medical", "dental", "vision"],
        "conditions": {"type": "builtin"},
        "error_message_template": "Coverage tier '{value}' is not a recognized tier code.",
        "recommended_correction": "Map tier to a valid carrier code (EE, ES, EC, FAM, or Waived).",
    },
    {
        "rule_code": "VAL-012",
        "name": "Conflicting Enrollment Records",
        "description": "Detects multiple active enrollments for the same employee and benefit category.",
        "category": "conflicting_enrollments",
        "severity": "critical",
        "applicable_report_types": ["benefits_enrollment", "medical", "dental", "vision"],
        "conditions": {"type": "builtin"},
        "error_message_template": "Conflicting active enrollments found for employee '{employee_code}' in category '{value}'.",
        "recommended_correction": "Retain only one active plan per benefit category per employee.",
    },
    {
        "rule_code": "VAL-013",
        "name": "Incorrect Employer Group Assignment",
        "description": "Flags rows whose Employer Group Code does not match the selected employer group.",
        "category": "incorrect_employer_group",
        "severity": "critical",
        "applicable_report_types": ["employee_census", "benefits_enrollment", "medical", "dental", "vision"],
        "conditions": {"type": "builtin"},
        "error_message_template": "Row employer code '{value}' does not match selected employer group.",
        "recommended_correction": "Move misassigned records to the correct employer group file.",
    },
    {
        "rule_code": "VAL-014",
        "name": "Missing Employer Contribution",
        "description": "Flags active medical/dental enrollments where employer contribution is missing or negative.",
        "category": "missing_employer_contributions",
        "severity": "medium",
        "applicable_report_types": ["benefits_enrollment", "medical", "dental", "employer_contributions"],
        "conditions": {"type": "builtin"},
        "error_message_template": "Employer contribution is missing or invalid for active enrollment of '{employee_code}'.",
        "recommended_correction": "Populate the employer contribution amount according to the plan funding schedule.",
    },
    {
        "rule_code": "VAL-015",
        "name": "Inconsistent Records Between Files",
        "description": "Detects demographic or status inconsistencies between uploaded records and existing census/enrollment records.",
        "category": "inconsistent_records",
        "severity": "high",
        "applicable_report_types": ["employee_census", "benefits_enrollment", "medical", "dental", "vision"],
        "conditions": {"type": "builtin"},
        "error_message_template": "Record for '{employee_code}' is inconsistent with existing database records.",
        "recommended_correction": "Review source systems and reconcile the conflicting field value.",
    },
]


def parse_date_safe(val: Any) -> Tuple[Optional[date], bool]:
    """Returns (parsed_date, is_valid). Empty/None returns (None, True)."""
    if val is None or str(val).strip() == "":
        return None, True
    if isinstance(val, date) and not isinstance(val, datetime):
        return val, True
    if isinstance(val, datetime):
        return val.date(), True
    s = str(val).strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m-%d-%Y", "%Y/%m/%d", "%m/%d/%y", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(s, fmt).date(), True
        except ValueError:
            continue
    return None, False


def parse_decimal_safe(val: Any) -> Tuple[Optional[Decimal], bool]:
    if val is None or str(val).strip() == "":
        return None, True
    cleaned = str(val).strip().replace("$", "").replace(",", "")
    try:
        return Decimal(cleaned), True
    except InvalidOperation:
        return None, False


def ensure_system_rules(db: Session) -> None:
    """Seed built-in system validation rules if not already present."""
    existing_codes = {
        r[0]
        for r in db.query(ValidationRule.rule_code)
        .filter(ValidationRule.is_system_rule.is_(True), ValidationRule.organization_id.is_(None))
        .all()
    }
    for rule_def in SYSTEM_VALIDATION_RULES:
        if rule_def["rule_code"] not in existing_codes:
            db.add(
                ValidationRule(
                    organization_id=None,
                    is_system_rule=True,
                    is_enabled=True,
                    **rule_def,
                )
            )
    db.flush()


def get_active_rules_for_org(db: Session, organization_id: UUID, report_type: str) -> List[ValidationRule]:
    ensure_system_rules(db)
    sys_rules = (
        db.query(ValidationRule)
        .filter(ValidationRule.organization_id.is_(None), ValidationRule.is_enabled.is_(True))
        .all()
    )
    org_rules = (
        db.query(ValidationRule)
        .filter(ValidationRule.organization_id == organization_id)
        .all()
    )
    org_by_code = {r.rule_code: r for r in org_rules}
    merged: List[ValidationRule] = []
    for sr in sys_rules:
        if sr.rule_code in org_by_code:
            if org_by_code[sr.rule_code].is_enabled:
                merged.append(org_by_code[sr.rule_code])
        else:
            merged.append(sr)
    for orule in org_rules:
        if not orule.is_system_rule and orule.is_enabled:
            merged.append(orule)
    return merged


def run_validation(
    db: Session,
    organization_id: UUID,
    employer_group: EmployerGroup,
    report_type: str,
    mapped_records: List[Dict[str, Any]],
    import_id: Optional[UUID] = None,
    source_file: Optional[str] = None,
) -> Tuple[List[ValidationResult], Dict[str, Any]]:
    """Deterministic validation engine evaluating all 15 built-in categories plus custom org rules."""
    active_rules = get_active_rules_for_org(db, organization_id, report_type)
    enabled_codes = {r.rule_code for r in active_rules}
    custom_rules = [r for r in active_rules if not r.is_system_rule]

    # Clear previous results for this import if re-running
    if import_id:
        db.query(ValidationResult).filter(
            ValidationResult.organization_id == organization_id,
            ValidationResult.import_id == import_id,
        ).delete()

    existing_employees = (
        db.query(Employee)
        .filter(
            Employee.organization_id == organization_id,
            Employee.employer_group_id == employer_group.id,
        )
        .all()
    )
    emp_by_code = {e.employee_code.strip().upper(): e for e in existing_employees if e.employee_code}

    existing_enrollments = (
        db.query(BenefitEnrollment)
        .filter(
            BenefitEnrollment.organization_id == organization_id,
            BenefitEnrollment.employer_group_id == employer_group.id,
        )
        .all()
    )
    active_enrollments_by_emp: Dict[str, List[BenefitEnrollment]] = {}
    for enr in existing_enrollments:
        key = (enr.employee_code or "").strip().upper()
        if enr.enrollment_status == "active":
            active_enrollments_by_emp.setdefault(key, []).append(enr)

    findings: List[ValidationResult] = []
    seen_emp_codes: set = set()
    seen_name_dob: set = set()
    seen_dependents: set = set()
    seen_active_cat: set = set()

    def add_finding(
        rule_code: str,
        rule_name: str,
        category: str,
        severity: str,
        row_num: Optional[int],
        emp_code: Optional[str],
        field_name: Optional[str],
        observed: Optional[Any],
        message: str,
        correction: str,
    ) -> None:
        if rule_code.startswith("VAL-") and rule_code not in enabled_codes:
            return
        res = ValidationResult(
            organization_id=organization_id,
            employer_group_id=employer_group.id,
            import_id=import_id,
            rule_code=rule_code,
            rule_name=rule_name,
            category=category,
            severity=severity,
            row_number=row_num,
            employee_code=str(emp_code)[:64] if emp_code else None,
            field_name=field_name,
            observed_value=str(observed)[:250] if observed is not None else None,
            error_message=message,
            recommended_correction=correction,
            source_file=source_file,
            status="open",
        )
        findings.append(res)

    is_census = report_type == "employee_census"
    is_dependent = report_type == "dependent_information"
    is_enrollment = not is_census and not is_dependent

    for rec in mapped_records:
        row_num = rec.get("_row_number")
        emp_code_raw = rec.get("employee_code")
        emp_code = str(emp_code_raw).strip() if emp_code_raw else ""
        emp_key = emp_code.upper()

        # VAL-006: Missing Employee ID
        if not emp_code:
            add_finding(
                "VAL-006", "Missing Employee ID", "missing_employee_ids", "critical",
                row_num, None, "employee_code", None,
                f"Row {row_num} is missing a required Employee ID.",
                "Assign the employer's canonical Employee ID before importing.",
            )

        # VAL-013: Incorrect Employer Group Assignment
        row_employer_code = rec.get("employer_code")
        if row_employer_code and str(row_employer_code).strip().upper() != employer_group.employer_code.strip().upper():
            add_finding(
                "VAL-013", "Incorrect Employer Group Assignment", "incorrect_employer_group", "critical",
                row_num, emp_code, "employer_code", row_employer_code,
                f"Row {row_num} has employer code '{row_employer_code}', expected '{employer_group.employer_code}'.",
                "Verify employer group assignment and move row to the correct employer group file.",
            )

        # VAL-003: Invalid Email Formats
        for email_field in ("work_email", "personal_email"):
            email_val = rec.get(email_field)
            if email_val and not EMAIL_REGEX.match(str(email_val).strip()):
                add_finding(
                    "VAL-003", "Invalid Email Format", "invalid_email_formats", "medium",
                    row_num, emp_code, email_field, email_val,
                    f"Invalid email format '{email_val}' in {email_field}.",
                    "Correct the email address syntax (e.g., user@company.com).",
                )

        # VAL-002: Invalid Dates
        parsed_dates: Dict[str, Optional[date]] = {}
        for df in ("date_of_birth", "hire_date", "termination_date", "effective_date", "eligibility_date"):
            if df in rec and rec.get(df) is not None:
                dt, valid = parse_date_safe(rec.get(df))
                if not valid:
                    add_finding(
                        "VAL-002", "Invalid Date Format or Value", "invalid_dates", "high",
                        row_num, emp_code, df, rec.get(df),
                        f"Field '{df}' contains an invalid date '{rec.get(df)}'.",
                        "Use a valid YYYY-MM-DD calendar date.",
                    )
                else:
                    parsed_dates[df] = dt

        if parsed_dates.get("hire_date") and parsed_dates.get("termination_date"):
            if parsed_dates["termination_date"] < parsed_dates["hire_date"]:
                add_finding(
                    "VAL-002", "Invalid Date Format or Value", "invalid_dates", "high",
                    row_num, emp_code, "termination_date", rec.get("termination_date"),
                    "Termination date is earlier than hire date.",
                    "Verify hire and termination dates in the HRIS source.",
                )

        if is_census:
            # VAL-001: Missing required census fields
            for req in ("first_name", "last_name", "date_of_birth", "employment_status", "hire_date"):
                if not rec.get(req):
                    add_finding(
                        "VAL-001", "Missing Required Fields", "missing_required_fields", "high",
                        row_num, emp_code, req, None,
                        f"Required census field '{req}' is missing on row {row_num}.",
                        f"Provide a valid value for '{req}'.",
                    )

            # VAL-004: Duplicate employee records
            if emp_key:
                if emp_key in seen_emp_codes:
                    add_finding(
                        "VAL-004", "Duplicate Employee Records", "duplicate_employee_records", "critical",
                        row_num, emp_code, "employee_code", emp_code,
                        f"Duplicate Employee ID '{emp_code}' appears multiple times in this census file.",
                        "Merge or remove duplicate rows so each employee appears once.",
                    )
                seen_emp_codes.add(emp_key)

            fn = (rec.get("first_name") or "").strip().lower()
            ln = (rec.get("last_name") or "").strip().lower()
            dob_str = str(parsed_dates.get("date_of_birth") or rec.get("date_of_birth") or "")
            if fn and ln and dob_str:
                sig = (fn, ln, dob_str)
                if sig in seen_name_dob:
                    add_finding(
                        "VAL-004", "Duplicate Employee Records", "duplicate_employee_records", "high",
                        row_num, emp_code, "first_name", f"{fn} {ln}",
                        f"Potential duplicate employee matching Name + DOB on row {row_num}.",
                        "Review both records and confirm whether they represent the same person.",
                    )
                seen_name_dob.add(sig)

            # VAL-008: Terminated employee with active coverage in DB
            emp_status = (rec.get("employment_status") or "").strip().lower()
            if emp_status in ("terminated", "termed", "inactive") and emp_key in active_enrollments_by_emp:
                add_finding(
                    "VAL-008", "Terminated Employee With Active Coverage", "terminated_with_active_coverage", "critical",
                    row_num, emp_code, "employment_status", emp_status,
                    f"Employee '{emp_code}' is marked '{emp_status}' but has {len(active_enrollments_by_emp[emp_key])} active benefit enrollment(s).",
                    "Submit a coverage termination or COBRA event to the carrier immediately.",
                )

            # VAL-009: Active full-time employee missing benefit elections (only when employer has enrollments on file)
            if existing_enrollments and emp_status == "active" and emp_key and emp_key not in active_enrollments_by_emp:
                classification = (rec.get("employment_classification") or "full_time").strip().lower()
                if "full" in classification or classification in ("ft", "active", ""):
                    add_finding(
                        "VAL-009", "Eligible Employee Missing Benefit Elections", "missing_benefit_elections", "medium",
                        row_num, emp_code, "benefit_elections", "none",
                        f"Active employee '{emp_code}' has no active benefit elections on file.",
                        "Verify whether the employee waived coverage or is missing an enrollment record.",
                    )

            # VAL-015: Inconsistent DOB or email compared to existing employee
            if emp_key in emp_by_code:
                existing = emp_by_code[emp_key]
                new_dob = parsed_dates.get("date_of_birth")
                if existing.date_of_birth and new_dob and existing.date_of_birth != new_dob:
                    add_finding(
                        "VAL-015", "Inconsistent Records Between Files", "inconsistent_records", "high",
                        row_num, emp_code, "date_of_birth", str(new_dob),
                        f"DOB '{new_dob}' differs from existing census DOB '{existing.date_of_birth}' for '{emp_code}'.",
                        "Confirm the employee's true date of birth with HR before updating carriers.",
                    )

        elif is_dependent:
            for req in ("first_name", "last_name", "relationship_type", "date_of_birth"):
                if not rec.get(req):
                    add_finding(
                        "VAL-001", "Missing Required Fields", "missing_required_fields", "high",
                        row_num, emp_code, req, None,
                        f"Required dependent field '{req}' is missing on row {row_num}.",
                        f"Populate '{req}' for this dependent.",
                    )
            # VAL-010: Dependent without matching employee
            if emp_key and emp_key not in emp_by_code:
                add_finding(
                    "VAL-010", "Dependent Without Matching Employee", "orphan_dependent", "critical",
                    row_num, emp_code, "employee_code", emp_code,
                    f"Dependent references Employee ID '{emp_code}', which is not found in the employer census.",
                    "Import the employee census first or correct the subscriber Employee ID.",
                )
            # VAL-005: Duplicate dependent
            dep_sig = (
                emp_key,
                (rec.get("first_name") or "").strip().lower(),
                (rec.get("last_name") or "").strip().lower(),
                str(parsed_dates.get("date_of_birth") or rec.get("date_of_birth") or ""),
            )
            if dep_sig in seen_dependents:
                add_finding(
                    "VAL-005", "Duplicate Dependent Records", "duplicate_dependent_records", "high",
                    row_num, emp_code, "first_name", rec.get("first_name"),
                    f"Duplicate dependent entry detected for Employee ID '{emp_code}'.",
                    "Remove the duplicate dependent record.",
                )
            seen_dependents.add(dep_sig)

        elif is_enrollment:
            cat = (rec.get("benefit_category") or (report_type if report_type != "benefits_enrollment" else "")).strip()
            tier = (rec.get("coverage_tier") or "").strip()
            enr_status = (rec.get("enrollment_status") or "active").strip().lower()

            for req in ("plan_name", "coverage_tier", "effective_date"):
                if not rec.get(req) and enr_status != "waived":
                    add_finding(
                        "VAL-001", "Missing Required Fields", "missing_required_fields", "high",
                        row_num, emp_code, req, None,
                        f"Required enrollment field '{req}' is missing on row {row_num}.",
                        f"Provide a valid value for '{req}'.",
                    )

            # VAL-011: Invalid coverage tier
            if tier and tier.upper() not in VALID_COVERAGE_TIERS:
                add_finding(
                    "VAL-011", "Invalid Coverage Tier", "invalid_coverage_tiers", "high",
                    row_num, emp_code, "coverage_tier", tier,
                    f"Coverage tier '{tier}' is not a valid standard tier code.",
                    "Use a standard tier code such as EE, ES, EC, FAM, or Waived.",
                )

            # VAL-012: Conflicting active enrollments for same employee + category
            if emp_key and cat and enr_status == "active":
                enr_sig = (emp_key, cat.lower())
                if enr_sig in seen_active_cat:
                    add_finding(
                        "VAL-012", "Conflicting Enrollment Records", "conflicting_enrollments", "critical",
                        row_num, emp_code, "benefit_category", cat,
                        f"Employee '{emp_code}' has multiple active enrollments in category '{cat}'.",
                        "Remove or terminate the duplicate plan election for this category.",
                    )
                seen_active_cat.add(enr_sig)

            # VAL-014: Missing employer contribution for active medical/dental
            if enr_status == "active" and cat.lower() in ("medical", "dental", "vision"):
                er_val, er_valid = parse_decimal_safe(rec.get("employer_contribution"))
                if not er_valid or er_val is None or er_val < 0:
                    add_finding(
                        "VAL-014", "Missing Employer Contribution", "missing_employer_contributions", "medium",
                        row_num, emp_code, "employer_contribution", rec.get("employer_contribution"),
                        f"Missing or invalid employer contribution for active {cat} enrollment of '{emp_code}'.",
                        "Enter the employer contribution amount per the employer's contribution strategy.",
                    )

            # Cross-check against existing employee census
            if emp_key in emp_by_code:
                emp = emp_by_code[emp_key]
                # VAL-008: Terminated employee with active coverage
                if emp.employment_status in ("terminated", "termed") and enr_status == "active":
                    add_finding(
                        "VAL-008", "Terminated Employee With Active Coverage", "terminated_with_active_coverage", "critical",
                        row_num, emp_code, "enrollment_status", enr_status,
                        f"Employee '{emp_code}' is terminated (status: {emp.employment_status}) but has active '{cat}' coverage.",
                        "Terminate coverage effective on the plan termination date or switch to COBRA.",
                    )
                # VAL-007: Coverage effective date before hire date
                eff_dt = parsed_dates.get("effective_date")
                if eff_dt and emp.hire_date and eff_dt < emp.hire_date:
                    add_finding(
                        "VAL-007", "Incorrect Coverage Effective Date", "incorrect_effective_dates", "high",
                        row_num, emp_code, "effective_date", str(eff_dt),
                        f"Coverage effective date ({eff_dt}) is earlier than hire date ({emp.hire_date}) for '{emp_code}'.",
                        "Correct the effective date to be on or after the employee's eligibility date.",
                    )
                if eff_dt and emp.termination_date and eff_dt > emp.termination_date and enr_status == "active":
                    add_finding(
                        "VAL-007", "Incorrect Coverage Effective Date", "incorrect_effective_dates", "critical",
                        row_num, emp_code, "effective_date", str(eff_dt),
                        f"Coverage effective date ({eff_dt}) is after employee termination date ({emp.termination_date}).",
                        "Remove the post-termination enrollment or verify rehire date.",
                    )
            elif emp_key and existing_employees:
                # VAL-015: Employee in enrollment not found in census
                add_finding(
                    "VAL-015", "Inconsistent Records Between Files", "inconsistent_records", "high",
                    row_num, emp_code, "employee_code", emp_code,
                    f"Employee '{emp_code}' appears in the enrollment file but is not present in the latest census.",
                    "Verify employment status and ensure the employee census is up to date.",
                )

        # Evaluate Custom Organization Rules
        for cr in custom_rules:
            cond = cr.conditions or {}
            field = cond.get("field")
            operator = cond.get("operator")
            expected = cond.get("value")
            if not field or not operator:
                continue
            observed = rec.get(field)
            violated = False
            if operator == "required":
                violated = observed is None or str(observed).strip() == ""
            elif operator == "regex" and observed is not None:
                violated = re.match(str(expected), str(observed)) is None
            elif operator == "in_list" and observed is not None:
                allowed = [x.strip().lower() for x in str(expected).split(",")]
                violated = str(observed).strip().lower() not in allowed
            elif operator == "min_value" and observed is not None:
                dec, ok = parse_decimal_safe(observed)
                if ok and dec is not None:
                    violated = dec < Decimal(str(expected))
            elif operator == "max_value" and observed is not None:
                dec, ok = parse_decimal_safe(observed)
                if ok and dec is not None:
                    violated = dec > Decimal(str(expected))
            elif operator == "not_equals" and observed is not None:
                violated = str(observed).strip().lower() == str(expected).strip().lower()

            if violated:
                msg = cr.error_message_template.replace("{field}", str(field)).replace("{value}", str(observed))
                add_finding(
                    cr.rule_code, cr.name, cr.category, cr.severity,
                    row_num, emp_code, field, observed, msg, cr.recommended_correction,
                )

    for f in findings:
        db.add(f)
    db.flush()

    severity_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0, "informational": 0}
    rows_with_errors = set()
    for f in findings:
        severity_counts[f.severity] = severity_counts.get(f.severity, 0) + 1
        if f.row_number:
            rows_with_errors.add(f.row_number)

    total_rows = len(mapped_records)
    valid_rows = max(0, total_rows - len(rows_with_errors))
    summary = {
        "total_rows": total_rows,
        "valid_rows": valid_rows,
        "error_count": len(findings),
        "critical_count": severity_counts["critical"],
        "severity_breakdown": severity_counts,
        "pass_rate": round((valid_rows / total_rows) * 100, 1) if total_rows else 100.0,
    }
    return findings, summary
