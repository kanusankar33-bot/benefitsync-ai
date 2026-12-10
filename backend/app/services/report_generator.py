import csv
import io
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from fpdf import FPDF
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from sqlalchemy.orm import Session

from app.models.benefits import BenefitEnrollment, Dependent, Employee, EmployerGroup
from app.models.imports import ImportJob
from app.models.operations import AuditLog
from app.models.reconciliation import ReconciliationResult
from app.models.validation import ValidationResult

REPORT_TYPES = {
    "employee_census": "Employee Census Report",
    "benefits_enrollment": "Benefits Enrollment Report",
    "missing_information": "Missing Information Report",
    "duplicate_employees": "Duplicate Employee Report",
    "reconciliation": "Reconciliation Report",
    "coverage_discrepancy": "Coverage Discrepancy Report",
    "dependent_validation": "Dependent Validation Report",
    "employer_contribution": "Employer Contribution Report",
    "import_history": "Import History Report",
    "audit": "Audit Report",
}


def build_report_dataset(
    db: Session,
    organization_id: UUID,
    report_type: str,
    employer_group_id: Optional[UUID] = None,
) -> Dict[str, Any]:
    employer_name = "All Employer Groups"
    if employer_group_id:
        eg = (
            db.query(EmployerGroup)
            .filter(EmployerGroup.id == employer_group_id, EmployerGroup.organization_id == organization_id)
            .first()
        )
        if eg:
            employer_name = eg.name

    columns: List[str] = []
    rows: List[List[Any]] = []
    severity_breakdown = {"critical": 0, "high": 0, "medium": 0, "low": 0, "informational": 0}
    recommendations: List[str] = []

    if report_type == "employee_census":
        q = db.query(Employee).filter(Employee.organization_id == organization_id)
        if employer_group_id:
            q = q.filter(Employee.employer_group_id == employer_group_id)
        emps = q.order_by(Employee.employee_code).all()
        columns = ["Employee ID", "First Name", "Last Name", "Status", "Hire Date", "Termination Date", "Work Email", "Department", "Classification"]
        for e in emps:
            rows.append([e.employee_code, e.first_name, e.last_name, e.employment_status, str(e.hire_date or ""), str(e.termination_date or ""), e.work_email or "", e.department or "", e.employment_classification or ""])
        recommendations.append("Verify terminated employees have matching termination dates and carrier terminations.")

    elif report_type == "benefits_enrollment":
        q = db.query(BenefitEnrollment).filter(BenefitEnrollment.organization_id == organization_id)
        if employer_group_id:
            q = q.filter(BenefitEnrollment.employer_group_id == employer_group_id)
        enrs = q.order_by(BenefitEnrollment.employee_code).all()
        columns = ["Employee ID", "Category", "Plan Name", "Tier", "Status", "EE Contrib", "ER Contrib", "Effective Date", "Carrier"]
        for r in enrs:
            rows.append([r.employee_code, r.benefit_category, r.plan_name, r.coverage_tier or "", r.enrollment_status, str(r.employee_contribution or 0), str(r.employer_contribution or 0), str(r.effective_date or ""), r.carrier_name or ""])
        recommendations.append("Audit active enrollments against payroll deductions before carrier billing lock.")

    elif report_type in ("missing_information", "duplicate_employees", "dependent_validation"):
        q = db.query(ValidationResult).filter(ValidationResult.organization_id == organization_id)
        if employer_group_id:
            q = q.filter(ValidationResult.employer_group_id == employer_group_id)
        if report_type == "missing_information":
            q = q.filter(ValidationResult.category.in_(["missing_required_fields", "missing_employee_ids", "missing_benefit_elections", "missing_employer_contributions"]))
        elif report_type == "duplicate_employees":
            q = q.filter(ValidationResult.category.in_(["duplicate_employee_records", "duplicate_dependent_records"]))
        elif report_type == "dependent_validation":
            q = q.filter(ValidationResult.category.in_(["orphan_dependent", "duplicate_dependent_records"]))
        vals = q.order_by(ValidationResult.created_at.desc()).all()
        columns = ["Rule", "Severity", "Employee ID", "Field", "Error Message", "Recommended Correction", "Status", "Source File"]
        for v in vals:
            severity_breakdown[v.severity] = severity_breakdown.get(v.severity, 0) + 1
            rows.append([v.rule_code, v.severity, v.employee_code or "", v.field_name or "", v.error_message, v.recommended_correction, v.status, v.source_file or ""])
        recommendations.append("Resolve all Critical and High severity findings prior to carrier EDI submission.")

    elif report_type in ("reconciliation", "coverage_discrepancy"):
        q = db.query(ReconciliationResult).filter(ReconciliationResult.organization_id == organization_id)
        if employer_group_id:
            q = q.filter(ReconciliationResult.employer_group_id == employer_group_id)
        if report_type == "coverage_discrepancy":
            q = q.filter(ReconciliationResult.discrepancy_type.in_(["terminated_active_coverage", "effective_date_mismatch", "coverage_mismatch", "tier_mismatch", "contribution_discrepancy"]))
        recs = q.order_by(ReconciliationResult.created_at.desc()).all()
        columns = ["Discrepancy Type", "Severity", "Employee ID", "Match Strategy", "Source A", "Source B", "Details", "Recommended Action", "Status"]
        for r in recs:
            severity_breakdown[r.severity] = severity_breakdown.get(r.severity, 0) + 1
            rows.append([r.discrepancy_type, r.severity, r.employee_code or "", r.match_strategy or "", r.source_a_file or "", r.source_b_file or "", r.details, r.recommended_action, r.status])
        recommendations.append("Review manual_review items before merging uncertain Name+DOB matches.")

    elif report_type == "employer_contribution":
        q = db.query(BenefitEnrollment).filter(BenefitEnrollment.organization_id == organization_id, BenefitEnrollment.enrollment_status == "active")
        if employer_group_id:
            q = q.filter(BenefitEnrollment.employer_group_id == employer_group_id)
        enrs = q.all()
        columns = ["Employee ID", "Category", "Plan Name", "Tier", "Employee Contribution", "Employer Contribution", "Total Monthly"]
        for r in enrs:
            ee = float(r.employee_contribution or 0)
            er = float(r.employer_contribution or 0)
            rows.append([r.employee_code, r.benefit_category, r.plan_name, r.coverage_tier or "", f"{ee:.2f}", f"{er:.2f}", f"{ee + er:.2f}"])
        recommendations.append("Confirm employer contributions match plan funding tier percentages.")

    elif report_type == "import_history":
        q = db.query(ImportJob).filter(ImportJob.organization_id == organization_id)
        if employer_group_id:
            q = q.filter(ImportJob.employer_group_id == employer_group_id)
        imps = q.order_by(ImportJob.created_at.desc()).all()
        columns = ["Import ID", "Report Type", "Source", "Status", "Total Rows", "Valid Rows", "Errors", "Critical", "Created At"]
        for i in imps:
            rows.append([str(i.id)[:8], i.report_type, i.source_type, i.status, i.total_rows, i.valid_rows, i.error_count, i.critical_count, i.created_at.strftime("%Y-%m-%d %H:%M")])
        recommendations.append("Investigate any failed imports or high-error batches.")

    elif report_type == "audit":
        logs = (
            db.query(AuditLog)
            .filter(AuditLog.organization_id == organization_id)
            .order_by(AuditLog.created_at.desc())
            .limit(500)
            .all()
        )
        columns = ["Timestamp", "Action", "Resource Type", "Resource ID", "Status", "IP Address"]
        for a in logs:
            rows.append([a.created_at.strftime("%Y-%m-%d %H:%M:%S"), a.action, a.resource_type, a.resource_id or "", a.status, a.ip_address or ""])
        recommendations.append("Retain audit logs per organization compliance and data retention policy.")

    else:
        raise ValueError(f"Unsupported report type: {report_type}")

    error_count = sum(severity_breakdown.values())
    return {
        "report_type": report_type,
        "report_title": REPORT_TYPES.get(report_type, report_type),
        "employer_name": employer_name,
        "report_date": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "total_records": len(rows),
        "error_count": error_count,
        "severity_breakdown": severity_breakdown,
        "recommended_actions": recommendations,
        "columns": columns,
        "rows": rows,
    }


def export_report(dataset: Dict[str, Any], fmt: str) -> Tuple[bytes, str, str]:
    """Return (file_bytes, media_type, filename)."""
    slug = dataset["report_type"]
    date_tag = datetime.now(timezone.utc).strftime("%Y%m%d")

    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["BenefitSync AI Report", dataset["report_title"]])
        writer.writerow(["Employer Group", dataset["employer_name"]])
        writer.writerow(["Report Date", dataset["report_date"]])
        writer.writerow(["Total Records", dataset["total_records"], "Error Count", dataset["error_count"]])
        writer.writerow([])
        writer.writerow(dataset["columns"])
        for row in dataset["rows"]:
            writer.writerow(row)
        return buf.getvalue().encode("utf-8"), "text/csv", f"benefitsync_{slug}_{date_tag}.csv"

    if fmt == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.title = "Report"
        navy_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
        white_bold = Font(color="FFFFFF", bold=True)
        title_font = Font(size=13, bold=True, color="0F172A")

        ws.append([f"BenefitSync AI - {dataset['report_title']}"])
        ws["A1"].font = title_font
        ws.append(["Employer Group:", dataset["employer_name"], "Report Date:", dataset["report_date"]])
        ws.append(["Total Records:", dataset["total_records"], "Error Count:", dataset["error_count"]])
        ws.append(["Severity Breakdown:", str(dataset["severity_breakdown"])])
        ws.append([])

        header_row_idx = ws.max_row + 1
        ws.append(dataset["columns"])
        for col_idx in range(1, len(dataset["columns"]) + 1):
            cell = ws.cell(row=header_row_idx, column=col_idx)
            cell.fill = navy_fill
            cell.font = white_bold

        for row in dataset["rows"]:
            ws.append(row)

        buf = io.BytesIO()
        wb.save(buf)
        return (
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            f"benefitsync_{slug}_{date_tag}.xlsx",
        )

    if fmt == "pdf":
        pdf = FPDF(orientation="L", unit="mm", format="A4")
        pdf.set_auto_page_break(auto=True, margin=12)
        pdf.add_page()
        pdf.set_fill_color(15, 23, 42)
        pdf.rect(0, 0, 297, 22, "F")
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 14)
        pdf.set_xy(10, 6)
        pdf.cell(0, 8, f"BenefitSync AI  |  {dataset['report_title']}", ln=True)

        pdf.set_text_color(30, 41, 59)
        pdf.set_font("Helvetica", "", 9)
        pdf.ln(10)
        pdf.cell(0, 6, f"Employer: {dataset['employer_name']}   |   Date: {dataset['report_date']}   |   Records: {dataset['total_records']}   |   Errors: {dataset['error_count']}", ln=True)
        sev = dataset["severity_breakdown"]
        pdf.cell(0, 6, f"Severity Breakdown: Critical={sev.get('critical', 0)}, High={sev.get('high', 0)}, Medium={sev.get('medium', 0)}, Low={sev.get('low', 0)}", ln=True)
        if dataset["recommended_actions"]:
            pdf.cell(0, 6, f"Recommended Action: {dataset['recommended_actions'][0]}", ln=True)
        pdf.ln(4)

        cols = dataset["columns"][:8]
        col_w = 277.0 / max(len(cols), 1)
        pdf.set_fill_color(16, 185, 129)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 8)
        for c in cols:
            pdf.cell(col_w, 7, str(c)[:24], border=1, fill=True)
        pdf.ln()

        pdf.set_text_color(30, 41, 59)
        pdf.set_font("Helvetica", "", 7.5)
        for row in dataset["rows"][:150]:
            for val in row[:8]:
                safe_txt = str(val if val is not None else "").encode("latin-1", "replace").decode("latin-1")
                pdf.cell(col_w, 6, safe_txt[:34], border=1)
            pdf.ln()

        raw = pdf.output()
        return bytes(raw), "application/pdf", f"benefitsync_{slug}_{date_tag}.pdf"

    raise ValueError(f"Unsupported export format: {fmt}")
