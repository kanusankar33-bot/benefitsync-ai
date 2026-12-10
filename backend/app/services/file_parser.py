import hashlib
import io
import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pandas as pd
from fastapi import HTTPException, status

ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls"}
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

# Standard BenefitSync canonical target fields per report type
CANONICAL_FIELDS: Dict[str, List[Dict[str, Any]]] = {
    "employee_census": [
        {"key": "employee_code", "label": "Employee ID", "required": True},
        {"key": "external_id", "label": "External ID", "required": False},
        {"key": "first_name", "label": "First Name", "required": True},
        {"key": "middle_name", "label": "Middle Name", "required": False},
        {"key": "last_name", "label": "Last Name", "required": True},
        {"key": "date_of_birth", "label": "Date of Birth", "required": True},
        {"key": "employment_status", "label": "Employment Status", "required": True},
        {"key": "hire_date", "label": "Hire Date", "required": True},
        {"key": "termination_date", "label": "Termination Date", "required": False},
        {"key": "work_email", "label": "Work Email", "required": True},
        {"key": "personal_email", "label": "Personal Email", "required": False},
        {"key": "phone_number", "label": "Phone Number", "required": False},
        {"key": "department", "label": "Department", "required": False},
        {"key": "job_title", "label": "Job Title", "required": False},
        {"key": "location", "label": "Location", "required": False},
        {"key": "salary", "label": "Salary", "required": False},
        {"key": "employment_classification", "label": "Employment Classification", "required": False},
        {"key": "work_hours", "label": "Work Hours", "required": False},
        {"key": "eligibility_date", "label": "Eligibility Date", "required": False},
    ],
    "benefits_enrollment": [
        {"key": "employee_code", "label": "Employee ID", "required": True},
        {"key": "first_name", "label": "First Name", "required": False},
        {"key": "last_name", "label": "Last Name", "required": False},
        {"key": "work_email", "label": "Work Email", "required": False},
        {"key": "date_of_birth", "label": "Date of Birth", "required": False},
        {"key": "benefit_category", "label": "Benefit Category", "required": True},
        {"key": "plan_name", "label": "Plan Name", "required": True},
        {"key": "coverage_tier", "label": "Coverage Tier", "required": True},
        {"key": "coverage_amount", "label": "Coverage Amount", "required": False},
        {"key": "employee_contribution", "label": "Employee Contribution", "required": True},
        {"key": "employer_contribution", "label": "Employer Contribution", "required": True},
        {"key": "effective_date", "label": "Effective Date", "required": True},
        {"key": "termination_date", "label": "Termination Date", "required": False},
        {"key": "enrollment_status", "label": "Enrollment Status", "required": True},
        {"key": "carrier_name", "label": "Carrier Name", "required": False},
        {"key": "employer_code", "label": "Employer Group Code", "required": False},
    ],
    "dependent_information": [
        {"key": "employee_code", "label": "Employee ID", "required": True},
        {"key": "first_name", "label": "Dependent First Name", "required": True},
        {"key": "last_name", "label": "Dependent Last Name", "required": True},
        {"key": "relationship_type", "label": "Relationship", "required": True},
        {"key": "date_of_birth", "label": "Date of Birth", "required": True},
        {"key": "is_covered", "label": "Covered", "required": False},
    ],
}

SYNONYM_MAP: Dict[str, List[str]] = {
    "employee_code": ["employee_id", "emp_id", "empid", "ee_id", "employee_code", "employee_number", "emp_no", "id"],
    "external_id": ["external_id", "payroll_id", "hris_id", "ssn_ref", "alt_id"],
    "first_name": ["first_name", "firstname", "fname", "first", "given_name", "dep_first_name"],
    "middle_name": ["middle_name", "middlename", "mname", "middle"],
    "last_name": ["last_name", "lastname", "lname", "last", "surname", "family_name", "dep_last_name"],
    "date_of_birth": ["date_of_birth", "dob", "birth_date", "birthdate"],
    "employment_status": ["employment_status", "emp_status", "status", "work_status"],
    "hire_date": ["hire_date", "hiredate", "start_date", "date_of_hire", "doh"],
    "termination_date": ["termination_date", "term_date", "termdate", "end_date", "coverage_end_date"],
    "work_email": ["work_email", "email", "email_address", "business_email", "ee_email"],
    "personal_email": ["personal_email", "home_email", "alt_email"],
    "phone_number": ["phone_number", "phone", "mobile", "cell_phone", "work_phone"],
    "department": ["department", "dept", "division", "cost_center"],
    "job_title": ["job_title", "title", "position", "role"],
    "location": ["location", "work_location", "office", "site", "state"],
    "salary": ["salary", "annual_salary", "base_salary", "compensation", "pay"],
    "employment_classification": ["employment_classification", "classification", "emp_type", "employee_type", "class"],
    "work_hours": ["work_hours", "hours", "weekly_hours", "hours_per_week"],
    "eligibility_date": ["eligibility_date", "elig_date", "benefit_elig_date"],
    "benefit_category": ["benefit_category", "benefit_type", "category", "plan_type", "line_of_coverage", "coverage_type"],
    "plan_name": ["plan_name", "plan", "benefit_plan", "medical_plan"],
    "coverage_tier": ["coverage_tier", "tier", "election_tier", "coverage_level", "level"],
    "coverage_amount": ["coverage_amount", "volume", "benefit_amount", "face_amount"],
    "employee_contribution": ["employee_contribution", "ee_contribution", "ee_cost", "employee_cost", "deduction", "ee_premium"],
    "employer_contribution": ["employer_contribution", "er_contribution", "er_cost", "employer_cost", "er_premium"],
    "effective_date": ["effective_date", "eff_date", "coverage_effective_date", "coverage_start_date", "benefit_start_date"],
    "enrollment_status": ["enrollment_status", "election_status", "coverage_status", "status"],
    "carrier_name": ["carrier_name", "carrier", "insurer", "vendor"],
    "employer_code": ["employer_code", "employer_id", "group_id", "group_code", "client_code"],
    "relationship_type": ["relationship_type", "relationship", "rel", "dep_relationship"],
    "is_covered": ["is_covered", "covered", "active"],
}


def get_canonical_fields(report_type: str) -> List[Dict[str, Any]]:
    if report_type in CANONICAL_FIELDS:
        return CANONICAL_FIELDS[report_type]
    # All specific benefit report types (medical, dental, vision, etc.) use benefits_enrollment schema
    return CANONICAL_FIELDS["benefits_enrollment"]


def sanitize_cell(value: Any) -> Any:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, str):
        val = value.strip()
        if not val or val.lower() in ("nan", "none", "null", "n/a"):
            return None
        # Defang CSV/Excel formula injection
        if val.startswith(FORMULA_PREFIXES):
            val = "'" + val
        return val
    return value


def validate_and_parse_upload(
    filename: str,
    content: bytes,
    max_size_mb: int = 25,
) -> Tuple[List[str], List[Dict[str, Any]], str]:
    """Validate untrusted uploaded CSV/XLSX file and parse into sanitized rows."""
    if not filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Filename is required")

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{ext}'. Allowed formats: CSV, XLSX.",
        )

    size_bytes = len(content)
    if size_bytes == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty")
    if size_bytes > max_size_mb * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {max_size_mb} MB",
        )

    # Basic malware/executable magic-byte rejection
    if content[:2] in (b"MZ", b"#!") or content[:4] == b"\x7fELF":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Security check failed: executable binary content is not permitted.",
        )

    sha256_hash = hashlib.sha256(content).hexdigest()

    try:
        if ext == ".csv":
            try:
                text = content.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = content.decode("latin-1")
            df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
        else:
            # Verify ZIP signature for .xlsx
            if ext == ".xlsx" and content[:2] != b"PK":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid XLSX file header. File may be corrupted or mislabeled.",
                )
            df = pd.read_excel(io.BytesIO(content), dtype=str, engine="openpyxl")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to parse spreadsheet: {str(exc)[:200]}",
        )

    if df.empty or len(df.columns) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Spreadsheet contains no data rows or columns",
        )

    columns = [str(c).strip() for c in df.columns]
    df.columns = columns

    records: List[Dict[str, Any]] = []
    for idx, row in df.iterrows():
        clean_row = {"_row_number": int(idx) + 2}
        for col in columns:
            clean_row[col] = sanitize_cell(row[col])
        records.append(clean_row)

    return columns, records, sha256_hash


def suggest_column_mapping(detected_columns: List[str], report_type: str) -> Dict[str, str]:
    """Deterministically suggest source-column -> BenefitSync-field mapping."""
    canonical = {f["key"] for f in get_canonical_fields(report_type)}
    mapping: Dict[str, str] = {}
    used_targets = set()

    for col in detected_columns:
        normalized = re.sub(r"[^a-z0-9]+", "_", col.lower()).strip("_")
        matched_target = None
        if normalized in canonical and normalized not in used_targets:
            matched_target = normalized
        else:
            for target_key in canonical:
                if target_key in used_targets:
                    continue
                synonyms = SYNONYM_MAP.get(target_key, [])
                if normalized in synonyms:
                    matched_target = target_key
                    break
        if matched_target:
            mapping[col] = matched_target
            used_targets.add(matched_target)

    return mapping


def apply_column_mapping(
    raw_records: List[Dict[str, Any]],
    column_mapping: Dict[str, str],
) -> List[Dict[str, Any]]:
    """Transform raw spreadsheet rows into canonical BenefitSync records using the mapping."""
    mapped: List[Dict[str, Any]] = []
    for row in raw_records:
        item: Dict[str, Any] = {"_row_number": row.get("_row_number")}
        for source_col, target_field in column_mapping.items():
            if target_field:
                item[target_field] = row.get(source_col)
        mapped.append(item)
    return mapped
