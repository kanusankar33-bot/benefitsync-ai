from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.benefits import BenefitEnrollment, Employee, EmployerGroup
from app.models.imports import ImportJob
from app.models.reconciliation import ReconciliationJob, ReconciliationResult
from app.services.validation_engine import parse_date_safe, parse_decimal_safe


def match_employee_record(
    candidate: Dict[str, Any],
    by_emp_code: Dict[str, Dict[str, Any]],
    by_external_id: Dict[str, Dict[str, Any]],
    by_email: Dict[str, Dict[str, Any]],
    by_name_dob: Dict[Tuple[str, str, str], List[Dict[str, Any]]],
) -> Tuple[Optional[Dict[str, Any]], str, float, bool]:
    """
    Hierarchical employee matching:
      1. Employer-specific Employee ID (100% confidence)
      2. Configured External ID (95% confidence)
      3. Work Email (90% confidence)
      4. Name + DOB (70% confidence -> flagged for manual review, never auto-merged)
    Returns: (matched_record, strategy, confidence, needs_manual_review)
    """
    emp_code = (candidate.get("employee_code") or "").strip().upper()
    if emp_code and emp_code in by_emp_code:
        return by_emp_code[emp_code], "employee_id", 100.0, False

    ext_id = (candidate.get("external_id") or "").strip().upper()
    if ext_id and ext_id in by_external_id:
        return by_external_id[ext_id], "external_id", 95.0, False

    email = (candidate.get("work_email") or "").strip().lower()
    if email and email in by_email:
        return by_email[email], "email", 90.0, False

    fn = (candidate.get("first_name") or "").strip().lower()
    ln = (candidate.get("last_name") or "").strip().lower()
    dob_dt, _ = parse_date_safe(candidate.get("date_of_birth"))
    dob_str = str(dob_dt) if dob_dt else ""
    if fn and ln and dob_str:
        matches = by_name_dob.get((fn, ln, dob_str), [])
        if matches:
            # Lower-confidence match: flag for manual review, do not auto-merge
            return matches[0], "name_dob", 70.0, True

    return None, "unmatched", 0.0, False


def _index_records(records: List[Dict[str, Any]]):
    by_emp_code: Dict[str, Dict[str, Any]] = {}
    by_external_id: Dict[str, Dict[str, Any]] = {}
    by_email: Dict[str, Dict[str, Any]] = {}
    by_name_dob: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = {}

    for rec in records:
        ec = (rec.get("employee_code") or "").strip().upper()
        if ec and ec not in by_emp_code:
            by_emp_code[ec] = rec
        ext = (rec.get("external_id") or "").strip().upper()
        if ext and ext not in by_external_id:
            by_external_id[ext] = rec
        em = (rec.get("work_email") or "").strip().lower()
        if em and em not in by_email:
            by_email[em] = rec
        fn = (rec.get("first_name") or "").strip().lower()
        ln = (rec.get("last_name") or "").strip().lower()
        dob_dt, _ = parse_date_safe(rec.get("date_of_birth"))
        dob_str = str(dob_dt) if dob_dt else ""
        if fn and ln and dob_str:
            by_name_dob.setdefault((fn, ln, dob_str), []).append(rec)

    return by_emp_code, by_external_id, by_email, by_name_dob


def run_reconciliation(
    db: Session,
    organization_id: UUID,
    employer_group: EmployerGroup,
    user_id: Optional[UUID],
    name: str,
    source_a_type: str = "employee_census",
    source_b_type: str = "benefits_enrollment",
    source_a_import_id: Optional[UUID] = None,
    source_b_import_id: Optional[UUID] = None,
) -> ReconciliationJob:
    """
    Reconcile census vs benefits enrollments (from database or specific import snapshots).
    Produces traceable ReconciliationResult entries with source file and record references.
    """
    job = ReconciliationJob(
        organization_id=organization_id,
        employer_group_id=employer_group.id,
        created_by_id=user_id,
        name=name,
        source_a_type=source_a_type,
        source_b_type=source_b_type,
        source_a_import_id=source_a_import_id,
        source_b_import_id=source_b_import_id,
        status="running",
    )
    db.add(job)
    db.flush()

    # Load Source A (Census or Import A)
    source_a_label = "Employee Census (Database)"
    source_a_records: List[Dict[str, Any]] = []
    if source_a_import_id:
        imp_a = (
            db.query(ImportJob)
            .filter(ImportJob.id == source_a_import_id, ImportJob.organization_id == organization_id)
            .first()
        )
        if imp_a:
            source_a_label = imp_a.files[0].original_filename if imp_a.files else f"Import {str(imp_a.id)[:8]}"
            source_a_records = imp_a.parsed_records or []
    else:
        emps = (
            db.query(Employee)
            .filter(
                Employee.organization_id == organization_id,
                Employee.employer_group_id == employer_group.id,
            )
            .all()
        )
        for e in emps:
            source_a_records.append(
                {
                    "employee_code": e.employee_code,
                    "external_id": e.external_id,
                    "first_name": e.first_name,
                    "last_name": e.last_name,
                    "work_email": e.work_email,
                    "date_of_birth": str(e.date_of_birth) if e.date_of_birth else None,
                    "employment_status": e.employment_status,
                    "hire_date": str(e.hire_date) if e.hire_date else None,
                    "termination_date": str(e.termination_date) if e.termination_date else None,
                    "_ref": f"employee:{e.employee_code}",
                }
            )

    # Load Source B (Enrollments or Import B)
    source_b_label = "Benefits Enrollments (Database)"
    source_b_records: List[Dict[str, Any]] = []
    if source_b_import_id:
        imp_b = (
            db.query(ImportJob)
            .filter(ImportJob.id == source_b_import_id, ImportJob.organization_id == organization_id)
            .first()
        )
        if imp_b:
            source_b_label = imp_b.files[0].original_filename if imp_b.files else f"Import {str(imp_b.id)[:8]}"
            source_b_records = imp_b.parsed_records or []
    else:
        enrs = (
            db.query(BenefitEnrollment)
            .filter(
                BenefitEnrollment.organization_id == organization_id,
                BenefitEnrollment.employer_group_id == employer_group.id,
            )
            .all()
        )
        for enr in enrs:
            source_b_records.append(
                {
                    "employee_code": enr.employee_code,
                    "first_name": enr.employee.first_name if enr.employee else None,
                    "last_name": enr.employee.last_name if enr.employee else None,
                    "work_email": enr.employee.work_email if enr.employee else None,
                    "date_of_birth": str(enr.employee.date_of_birth) if (enr.employee and enr.employee.date_of_birth) else None,
                    "benefit_category": enr.benefit_category,
                    "plan_name": enr.plan_name,
                    "coverage_tier": enr.coverage_tier,
                    "employee_contribution": str(enr.employee_contribution) if enr.employee_contribution is not None else None,
                    "employer_contribution": str(enr.employer_contribution) if enr.employer_contribution is not None else None,
                    "effective_date": str(enr.effective_date) if enr.effective_date else None,
                    "enrollment_status": enr.enrollment_status,
                    "source_file_name": enr.source_file_name or source_b_label,
                    "_ref": f"enrollment:{enr.employee_code}:{enr.benefit_category}",
                }
            )

    a_emp, a_ext, a_email, a_name_dob = _index_records(source_a_records)
    results: List[ReconciliationResult] = []
    matched_a_codes = set()
    matched_count = 0
    unmatched_count = 0
    manual_review_count = 0

    def add_result(
        disc_type: str,
        severity: str,
        strategy: str,
        confidence: float,
        emp_code: Optional[str],
        ref_a: Optional[str],
        ref_b: Optional[str],
        details: str,
        action: str,
        diff: Dict[str, Any],
        status_val: str = "open",
        file_b: Optional[str] = None,
    ) -> None:
        r = ReconciliationResult(
            organization_id=organization_id,
            employer_group_id=employer_group.id,
            reconciliation_job_id=job.id,
            discrepancy_type=disc_type,
            severity=severity,
            match_strategy=strategy,
            match_confidence=Decimal(str(confidence)),
            employee_code=emp_code,
            source_a_file=source_a_label,
            source_a_ref=ref_a,
            source_b_file=file_b or source_b_label,
            source_b_ref=ref_b,
            details=details,
            recommended_action=action,
            diff_payload=diff,
            status=status_val,
        )
        results.append(r)

    # Compare every Source B record against Source A
    for idx, rec_b in enumerate(source_b_records):
        b_code = (rec_b.get("employee_code") or "").strip()
        b_ref = rec_b.get("_ref") or f"row:{rec_b.get('_row_number', idx + 2)}"
        b_file = rec_b.get("source_file_name") or source_b_label

        matched_a, strategy, confidence, needs_review = match_employee_record(
            rec_b, a_emp, a_ext, a_email, a_name_dob
        )

        if not matched_a:
            unmatched_count += 1
            add_result(
                "missing_in_census",
                "critical",
                "unmatched",
                0.0,
                b_code or None,
                None,
                b_ref,
                f"Employee '{b_code}' appears in {b_file} ({rec_b.get('benefit_category', 'enrollment')}) but does not appear in {source_a_label}.",
                "Verify employment status and confirm whether the employee should be added to the census or removed from carrier enrollment.",
                {"source_b": {"employee_code": b_code, "plan_name": rec_b.get("plan_name"), "tier": rec_b.get("coverage_tier")}},
                file_b=b_file,
            )
            continue

        matched_count += 1
        a_code = (matched_a.get("employee_code") or "").strip()
        a_ref = matched_a.get("_ref") or f"row:{matched_a.get('_row_number', '?')}"
        matched_a_codes.add(a_code.upper())

        # Uncertain match (Name + DOB) -> manual review queue
        if needs_review:
            manual_review_count += 1
            add_result(
                "uncertain_match",
                "high",
                strategy,
                confidence,
                b_code or a_code,
                a_ref,
                b_ref,
                f"Lower-confidence match ({confidence:.0f}% via Name + DOB) between census '{a_code}' and enrollment '{b_code}'. Not auto-merged.",
                "Manually confirm whether these two records represent the same employee and align their Employee IDs.",
                {"census_employee_code": a_code, "enrollment_employee_code": b_code, "strategy": strategy},
                status_val="manual_review",
                file_b=b_file,
            )

        # Different Employee IDs despite email/external ID match
        if a_code and b_code and a_code.upper() != b_code.upper() and not needs_review:
            add_result(
                "employee_id_mismatch",
                "high",
                strategy,
                confidence,
                a_code,
                a_ref,
                b_ref,
                f"Matched via {strategy}, but Employee ID differs: census has '{a_code}' while enrollment has '{b_code}'.",
                "Standardize the Employee ID across HRIS and benefits administration files.",
                {"census_id": a_code, "enrollment_id": b_code},
                file_b=b_file,
            )

        # Terminated employee with active coverage
        a_status = (matched_a.get("employment_status") or "").strip().lower()
        b_status = (rec_b.get("enrollment_status") or "active").strip().lower()
        if a_status in ("terminated", "termed", "inactive") and b_status == "active":
            add_result(
                "terminated_active_coverage",
                "critical",
                strategy,
                confidence,
                a_code,
                a_ref,
                b_ref,
                f"Employee '{a_code}' is '{a_status}' in census (term date: {matched_a.get('termination_date') or 'N/A'}) but has active '{rec_b.get('benefit_category', 'benefit')}' coverage.",
                "Submit carrier termination or COBRA continuation immediately to prevent overbilling.",
                {"employment_status": a_status, "enrollment_status": b_status, "plan": rec_b.get("plan_name")},
                file_b=b_file,
            )

        # Effective date before hire date
        hire_dt, _ = parse_date_safe(matched_a.get("hire_date"))
        eff_dt, _ = parse_date_safe(rec_b.get("effective_date"))
        if hire_dt and eff_dt and eff_dt < hire_dt:
            add_result(
                "effective_date_mismatch",
                "high",
                strategy,
                confidence,
                a_code,
                a_ref,
                b_ref,
                f"Enrollment effective date ({eff_dt}) precedes census hire date ({hire_dt}) for employee '{a_code}'.",
                "Adjust the coverage effective date to align with the employee's eligibility waiting period.",
                {"hire_date": str(hire_dt), "effective_date": str(eff_dt)},
                file_b=b_file,
            )

        # Contribution sanity check (negative or missing on active medical)
        if b_status == "active":
            er_dec, er_ok = parse_decimal_safe(rec_b.get("employer_contribution"))
            ee_dec, ee_ok = parse_decimal_safe(rec_b.get("employee_contribution"))
            if (er_ok and er_dec is not None and er_dec < 0) or (ee_ok and ee_dec is not None and ee_dec < 0):
                add_result(
                    "contribution_discrepancy",
                    "high",
                    strategy,
                    confidence,
                    a_code,
                    a_ref,
                    b_ref,
                    f"Negative contribution amount detected for employee '{a_code}' on plan '{rec_b.get('plan_name')}'.",
                    "Verify payroll deduction and employer contribution rates.",
                    {"employee_contribution": rec_b.get("employee_contribution"), "employer_contribution": rec_b.get("employer_contribution")},
                    file_b=b_file,
                )

    # Check active census employees missing from Source B
    for rec_a in source_a_records:
        a_code = (rec_a.get("employee_code") or "").strip()
        a_status = (rec_a.get("employment_status") or "active").strip().lower()
        if a_code and a_status == "active" and a_code.upper() not in matched_a_codes:
            unmatched_count += 1
            add_result(
                "missing_in_enrollment",
                "medium",
                "unmatched",
                0.0,
                a_code,
                rec_a.get("_ref") or f"row:{rec_a.get('_row_number', '?')}",
                None,
                f"Active employee '{a_code}' in {source_a_label} has no matching record in {source_b_label}.",
                "Confirm whether the employee waived coverage or missed enrollment submission.",
                {"employee_code": a_code, "employment_status": a_status},
            )

    for res in results:
        db.add(res)

    critical_count = sum(1 for r in results if r.severity == "critical")
    job.total_records_processed = len(source_a_records) + len(source_b_records)
    job.matched_records = matched_count
    job.unmatched_records = unmatched_count
    job.discrepancy_count = len(results)
    job.critical_errors = critical_count
    job.manual_review_count = manual_review_count
    job.status = "completed"
    job.completed_at = datetime.now(timezone.utc)
    job.summary_json = {
        "source_a_count": len(source_a_records),
        "source_b_count": len(source_b_records),
        "by_type": _count_by(results, "discrepancy_type"),
        "by_severity": _count_by(results, "severity"),
    }
    db.flush()
    return job


def _count_by(items: List[Any], attr: str) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for item in items:
        k = getattr(item, attr, "unknown") or "unknown"
        counts[k] = counts.get(k, 0) + 1
    return counts
