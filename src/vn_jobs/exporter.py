"""CSV & multi-sheet formatted Excel exporters covering all Section 8 and Section 10 deliverables."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, List

import openpyxl
import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from vn_jobs.config import Settings
from vn_jobs.database import DatabaseManager
from vn_jobs.models import (
    Company,
    CompanyContact,
    CompanyEmail,
    HistoricalJob,
    Job,
    Source,
    SourceCollectionLog,
)

logger = logging.getLogger(__name__)

_HEADER_FILL = PatternFill(start_color="1B365D", end_color="1B365D", fill_type="solid")
_HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
_DATA_FONT = Font(name="Calibri", size=10)
_ZEBRA_FILL = PatternFill(start_color="F5F7FA", end_color="F5F7FA", fill_type="solid")
_BORDER = Border(
    left=Side(style="thin", color="D9E1E8"),
    right=Side(style="thin", color="D9E1E8"),
    top=Side(style="thin", color="D9E1E8"),
    bottom=Side(style="thin", color="D9E1E8"),
)


def _write_df_to_sheet(wb: openpyxl.Workbook, title: str, df: pd.DataFrame) -> None:
    """Write a DataFrame to a styled worksheet with freeze panes, filters, and safe widths."""
    ws = wb.create_sheet(title=title[:31])
    if df.empty:
        ws.append(["No records yet"])
        return

    headers = list(df.columns)
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.border = _BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 26

    # Cap inline Excel rows per sheet to openpyxl safe threshold
    max_rows = min(len(df), 500_000)
    for row_idx, row in enumerate(df.iloc[:max_rows].itertuples(index=False, name=None), start=2):
        safe_row = ["" if (v is None or (isinstance(v, float) and pd.isna(v))) else str(v) if isinstance(v, (dict, list)) else v for v in row]
        ws.append(safe_row)
        if row_idx % 2 == 0:
            for col_idx in range(1, len(headers) + 1):
                ws.cell(row=row_idx, column=col_idx).fill = _ZEBRA_FILL

    for col_idx, col_name in enumerate(headers, start=1):
        sample_vals = df[col_name].head(40).tolist()
        max_len = max([len(str(col_name)), *(len(str(v)) for v in sample_vals if v is not None)], default=12)
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 3, 14), 48)

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{max_rows + 1}"


class VietnamJobsExporter:
    """Exports PostgreSQL/SQLite tables into all requested CSV and multi-tab Excel workbooks."""

    def __init__(self, db: DatabaseManager, settings: Settings) -> None:
        self.db = db
        self.settings = settings

    def _load_dataframes(self) -> Dict[str, pd.DataFrame]:
        with self.db.session() as sess:
            jobs_rows = [
                {
                    "Job ID": j.job_id,
                    "Original Job Title": j.original_job_title,
                    "Vietnamese Job Title": j.vietnamese_job_title,
                    "English Normalized Job Title": j.english_normalized_job_title,
                    "Job Category": j.job_category,
                    "Related Job Keywords": j.related_job_keywords,
                    "Company Name": j.company_name,
                    "Company Industry": j.company_industry,
                    "Company Description": j.company_description,
                    "Complete Job Description": j.complete_job_description,
                    "Job Requirements": j.job_requirements,
                    "Required Qualifications": j.required_qualifications,
                    "Required Experience": j.required_experience,
                    "Salary Minimum": j.salary_min,
                    "Salary Maximum": j.salary_max,
                    "Currency": j.currency,
                    "Salary Raw": j.salary_raw,
                    "Employment Type": j.employment_type,
                    "Working Hours": j.working_hours,
                    "Province / City": j.province_city,
                    "Historical Province": j.historical_province,
                    "Current Province (34 Units)": j.current_province,
                    "District / Location": j.district_location,
                    "Job Posting Date": j.job_posting_date,
                    "Application Deadline": j.application_deadline,
                    "Job Vacancy URL": j.job_vacancy_url,
                    "Original Job Portal": j.original_job_portal,
                    "Company Website": j.company_website,
                    "Official Company Career Page": j.official_company_career_page,
                    "Public Recruitment Email": j.public_recruitment_email,
                    "Public HR Email": j.public_hr_email,
                    "Public Careers Email": j.public_careers_email,
                    "Public Hiring Contact Email": j.public_hiring_contact_email,
                    "Public Company Contact Email": j.public_company_contact_email,
                    "Contact Person": j.contact_person_name,
                    "Contact Job Title": j.contact_person_title,
                    "Completeness Score": j.completeness_score,
                }
                for j in sess.query(Job).order_by(Job.id.desc()).all()
            ]

            companies_rows = [
                {
                    "company_id": c.company_id,
                    "company_name": c.company_name,
                    "tax_code_mst": c.tax_code_mst,
                    "official_website": c.official_website,
                    "official_domain": c.official_domain,
                    "industry": c.industry,
                    "company_description": c.company_description,
                    "company_size": c.company_size,
                    "province_city": c.province_city,
                    "historical_province": c.historical_province,
                    "current_province": c.current_province,
                    "address": c.address,
                    "official_career_page": c.official_career_page,
                    "linkedin_company_url": c.linkedin_company_url,
                    "linkedin_careers_url": c.linkedin_careers_url,
                    "linkedin_verified": c.linkedin_verified,
                    "public_hr_email": c.public_hr_email,
                    "public_recruitment_email": c.public_recruitment_email,
                    "public_careers_email": c.public_careers_email,
                    "published_business_contact": c.published_business_contact,
                    "verification_status": c.verification_status,
                    "source_portal": c.source_portal,
                }
                for c in sess.query(Company).order_by(Company.company_id.asc()).all()
            ]

            contacts_rows = [
                {
                    "company_id": cc.company_id,
                    "company_name": cc.company_name,
                    "official_website": cc.official_website,
                    "official_domain": cc.official_domain,
                    "linkedin_company_url": cc.linkedin_company_url,
                    "hr_email": cc.hr_email,
                    "recruitment_email": cc.recruitment_email,
                    "careers_email": cc.careers_email,
                    "jobs_email": cc.jobs_email,
                    "talent_acquisition_email": cc.talent_acquisition_email,
                    "general_company_email": cc.general_company_email,
                    "public_recruiter_name": cc.public_recruiter_name,
                    "recruiter_job_title": cc.recruiter_job_title,
                    "public_linkedin_profile_url": cc.public_linkedin_profile_url,
                    "email_source_url": cc.email_source_url,
                    "email_type": cc.email_type,
                    "verification_status": cc.verification_status,
                    "discovery_date": cc.discovery_date.isoformat() if cc.discovery_date else None,
                }
                for cc in sess.query(CompanyContact).order_by(CompanyContact.company_id.asc()).all()
            ]

            emails_rows = [
                {
                    "company_id": ce.company_id,
                    "company_name": ce.company_name,
                    "official_domain": ce.official_domain,
                    "email_address": ce.email_address,
                    "email_type": ce.email_type,
                    "email_source_url": ce.email_source_url,
                    "is_domain_matched": ce.is_domain_matched,
                    "mx_valid": ce.mx_valid,
                    "verification_status": ce.verification_status,
                    "discovery_date": ce.discovery_date.isoformat() if ce.discovery_date else None,
                }
                for ce in sess.query(CompanyEmail).order_by(CompanyEmail.company_id.asc()).all()
            ]

            sources_rows = [
                {
                    "source_id": s.source_id,
                    "name": s.name,
                    "base_url": s.base_url,
                    "portal_type": s.portal_type,
                    "access_method": s.access_method,
                    "rate_limit_rpm": s.rate_limit_rpm,
                    "enabled": s.enabled,
                    "robots_status": s.robots_status,
                    "notes": s.notes,
                    "last_collected_at": s.last_collected_at.isoformat() if s.last_collected_at else None,
                }
                for s in sess.query(Source).order_by(Source.name.asc()).all()
            ]

            logs_rows = [
                {
                    "run_id": lg.run_id,
                    "source_id": lg.source_id,
                    "source_name": lg.source_name,
                    "status": lg.status,
                    "pages_fetched": lg.pages_fetched,
                    "jobs_found": lg.jobs_found,
                    "jobs_inserted": lg.jobs_inserted,
                    "jobs_updated": lg.jobs_updated,
                    "duplicates_skipped": lg.duplicates_skipped,
                    "error_message": lg.error_message,
                    "started_at": lg.started_at.isoformat() if lg.started_at else None,
                    "finished_at": lg.finished_at.isoformat() if lg.finished_at else None,
                }
                for lg in sess.query(SourceCollectionLog).order_by(SourceCollectionLog.id.desc()).all()
            ]

            historical_rows = [
                {
                    "Job ID": hj.job_id,
                    "Original Job Title": hj.original_job_title,
                    "Vietnamese Job Title": hj.vietnamese_job_title,
                    "English Normalized Job Title": hj.english_normalized_job_title,
                    "Job Category": hj.job_category,
                    "Company Name": hj.company_name,
                    "Province / City": hj.province_city,
                    "Job Posting Date": hj.job_posting_date,
                    "Application Deadline": hj.application_deadline,
                    "Job Vacancy URL": hj.job_vacancy_url,
                    "Original Job Portal": hj.original_job_portal,
                    "Archived Reason": hj.archived_reason,
                    "Archived At": hj.archived_at.isoformat() if hj.archived_at else None,
                }
                for hj in sess.query(HistoricalJob).order_by(HistoricalJob.id.desc()).all()
            ]

        return {
            "jobs": pd.DataFrame(jobs_rows),
            "companies": pd.DataFrame(companies_rows),
            "contacts": pd.DataFrame(contacts_rows),
            "emails": pd.DataFrame(emails_rows),
            "sources": pd.DataFrame(sources_rows),
            "logs": pd.DataFrame(logs_rows),
            "historical": pd.DataFrame(historical_rows),
        }

    def export_all(self) -> Dict[str, Path]:
        """Generate all Section 8 & Section 10 CSV and Excel deliverables."""
        out = self.settings.export_dir
        out.mkdir(parents=True, exist_ok=True)
        dfs = self._load_dataframes()

        jobs_df = dfs["jobs"]
        companies_df = dfs["companies"]
        contacts_df = dfs["contacts"]
        emails_df = dfs["emails"]
        sources_df = dfs["sources"]
        logs_df = dfs["logs"]
        hist_df = dfs["historical"]

        # Summary KPI table
        stats_rows = [
            {"Metric": "Active Unique Job Vacancies", "Value": len(jobs_df)},
            {"Metric": "Archived / Expired Vacancies", "Value": len(hist_df)},
            {"Metric": "Unique Deduplicated Companies", "Value": len(companies_df)},
            {"Metric": "Verified LinkedIn Companies", "Value": int(companies_df["linkedin_verified"].sum()) if not companies_df.empty else 0},
            {"Metric": "Public Recruitment Emails Discovered", "Value": len(emails_df)},
            {"Metric": "Company Contact Profiles", "Value": len(contacts_df)},
            {"Metric": "Configured Portals & Sources", "Value": len(sources_df)},
        ]
        if not jobs_df.empty:
            for cat, cnt in jobs_df["Job Category"].value_counts().items():
                stats_rows.append({"Metric": f"Category: {cat}", "Value": int(cnt)})
        stats_df = pd.DataFrame(stats_rows)

        # 1. Section 8 CSV Exports
        paths: Dict[str, Path] = {}
        for key, df_val, fname in (
            ("vietnam_jobs_csv", jobs_df, "vietnam_jobs.csv"),
            ("vietnam_companies_csv", companies_df, "vietnam_companies.csv"),
            ("vietnam_recruitment_emails_csv", emails_df, "vietnam_recruitment_emails.csv"),
        ):
            p = out / fname
            df_val.to_csv(p, index=False, encoding="utf-8-sig")
            paths[key] = p

        # 2. Section 8 Excel Exports (multi-tab: Jobs, Companies, Recruitment Contacts, Sources, Collection Statistics)
        def _save_workbook(filename: str, sheets: List[tuple[str, pd.DataFrame]]) -> Path:
            wb = openpyxl.Workbook()
            wb.remove(wb.active)
            for sname, sdf in sheets:
                _write_df_to_sheet(wb, sname, sdf)
            p = out / filename
            wb.save(p)
            return p

        paths["vietnam_jobs_xlsx"] = _save_workbook(
            "vietnam_jobs.xlsx",
            [
                ("Jobs", jobs_df),
                ("Companies", companies_df),
                ("Recruitment Contacts", contacts_df),
                ("Sources", sources_df),
                ("Collection Statistics", stats_df),
                ("Collection Logs", logs_df),
                ("Historical Expired Jobs", hist_df),
            ],
        )

        paths["vietnam_companies_xlsx"] = _save_workbook(
            "vietnam_companies.xlsx",
            [
                ("Companies", companies_df),
                ("Recruitment Contacts", contacts_df),
                ("Jobs", jobs_df),
                ("Sources", sources_df),
                ("Collection Statistics", stats_df),
            ],
        )

        paths["vietnam_recruitment_emails_xlsx"] = _save_workbook(
            "vietnam_recruitment_emails.xlsx",
            [
                ("Recruitment Contacts", emails_df),
                ("Company Contact Matrix", contacts_df),
                ("Companies", companies_df),
                ("Sources", sources_df),
                ("Collection Statistics", stats_df),
            ],
        )

        # 3. Section 10 Excel Exports
        linkedin_df = (
            companies_df[
                [
                    "company_id", "company_name", "official_website", "official_domain",
                    "industry", "company_size", "current_province",
                    "linkedin_company_url", "linkedin_careers_url", "linkedin_verified",
                    "verification_status",
                ]
            ]
            if not companies_df.empty
            else pd.DataFrame()
        )
        paths["vietnam_company_linkedin_xlsx"] = _save_workbook(
            "vietnam_company_linkedin.xlsx",
            [("LinkedIn Profiles", linkedin_df), ("Collection Statistics", stats_df)],
        )

        hr_emails_df = (
            emails_df[emails_df["email_type"].isin(["hr", "recruitment", "careers", "jobs", "talent_acquisition"])]
            if not emails_df.empty
            else pd.DataFrame()
        )
        paths["vietnam_hr_emails_xlsx"] = _save_workbook(
            "vietnam_hr_emails.xlsx",
            [("HR & Recruitment Emails", hr_emails_df), ("All Public Emails", emails_df), ("Collection Statistics", stats_df)],
        )

        paths["vietnam_recruitment_contacts_xlsx"] = _save_workbook(
            "vietnam_recruitment_contacts.xlsx",
            [("Company Contacts", contacts_df), ("All Email Evidence", emails_df), ("Collection Statistics", stats_df)],
        )

        paths["vietnam_company_master_xlsx"] = _save_workbook(
            "vietnam_company_master.xlsx",
            [
                ("Companies", companies_df),
                ("Company Contacts", contacts_df),
                ("Public Emails", emails_df),
                ("LinkedIn Profiles", linkedin_df),
                ("Collection Statistics", stats_df),
            ],
        )

        logger.info("Exported %s CSV/Excel deliverables to %s", len(paths), out)
        return paths
