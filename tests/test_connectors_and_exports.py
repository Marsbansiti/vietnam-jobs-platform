"""Tests for Airflow DAG, HTML/JSON-LD portal parsing, end-to-end pipeline, and CSV/Excel exports."""

from __future__ import annotations

from pathlib import Path

import openpyxl
import pandas as pd

from vn_jobs.config import Settings
from vn_jobs.connectors.base import build_normalized_job_record
from vn_jobs.connectors.html_portals import extract_json_ld_job_postings
from vn_jobs.database import DatabaseManager
from vn_jobs.deduplication import upsert_company, upsert_job
from vn_jobs.exporter import VietnamJobsExporter
from vn_jobs.linkedin_research import CompanyIntelligenceEnricher
from vn_jobs.models import CompanyContact, CompanyEmail
from vn_jobs.pipeline import VietnamJobsPipeline


def test_json_ld_job_posting_extractor():
    html = """
    <html><head>
    <script type="application/ld+json">
    {"@context":"https://schema.org","@type":"JobPosting","title":"Financial Analyst",
     "description":"Analyze P&L and Excel models. Send CV to careers@saigonfin.vn",
     "hiringOrganization":{"@type":"Organization","name":"Saigon Fin","sameAs":"https://saigonfin.vn"}}
    </script>
    </head><body></body></html>
    """
    postings = extract_json_ld_job_postings(html)
    assert len(postings) == 1
    assert postings[0]["title"] == "Financial Analyst"


def test_full_enrichment_and_all_csv_excel_exports(test_db: DatabaseManager, temp_settings: Settings):
    with test_db.session() as sess:
        comp, _ = upsert_company(
            sess,
            {
                "company_name": "VietData Analytics Co., Ltd",
                "official_website": "https://vietdata.vn",
                "linkedin_company_url": "https://www.linkedin.com/company/vietdata-analytics",
                "linkedin_verified": True,
                "province_city": "Bình Dương",
                "industry": "Data Analytics",
            },
        )
        job = build_normalized_job_record(
            job_id="vd-1",
            original_job_title="Power BI Analyst",
            company_name="VietData Analytics Co., Ltd",
            job_vacancy_url="https://vietnamworks.com/power-bi-vd-1",
            original_job_portal="VietnamWorks",
            complete_job_description="Build Power BI dashboards. Apply via talent@vietdata.vn or hr@vietdata.vn",
            raw_location="Bình Dương",
            company_website="https://vietdata.vn",
            official_company_career_page="https://vietdata.vn/careers",
            contact_person_name="Nguyen Thi Lan",
            contact_person_title="Talent Acquisition Specialist",
            application_deadline="2099-12-31",
        )
        upsert_job(sess, job, company=comp)

        temp_settings.enable_website_email_discovery = False
        temp_settings.enable_linkedin_research = False
        enricher = CompanyIntelligenceEnricher(temp_settings, http_client=None)  # type: ignore
        stats = enricher.enrich_company(sess, comp)
        assert stats["emails_found"] == 2
        assert sess.query(CompanyEmail).count() == 2
        contact = sess.query(CompanyContact).first()
        assert contact is not None
        assert contact.hr_email == "hr@vietdata.vn"
        assert contact.talent_acquisition_email == "talent@vietdata.vn"
        assert contact.public_recruiter_name == "Nguyen Thi Lan"

    exporter = VietnamJobsExporter(test_db, temp_settings)
    outputs = exporter.export_all()

    expected_files = {
        "vietnam_jobs.csv",
        "vietnam_jobs.xlsx",
        "vietnam_companies.csv",
        "vietnam_companies.xlsx",
        "vietnam_recruitment_emails.csv",
        "vietnam_recruitment_emails.xlsx",
        "vietnam_company_linkedin.xlsx",
        "vietnam_hr_emails.xlsx",
        "vietnam_recruitment_contacts.xlsx",
        "vietnam_company_master.xlsx",
    }
    created_names = {p.name for p in outputs.values()}
    assert expected_files == created_names
    for path in outputs.values():
        assert path.exists() and path.stat().st_size > 0

    df_jobs = pd.read_csv(outputs["vietnam_jobs_csv"])
    assert len(df_jobs) == 1
    assert df_jobs.iloc[0]["Vietnamese Job Title"] == "Chuyên viên phân tích Power BI"
    assert df_jobs.iloc[0]["Current Province (34 Units)"] == "TP. Hồ Chí Minh"

    wb = openpyxl.load_workbook(outputs["vietnam_jobs_xlsx"])
    assert set(["Jobs", "Companies", "Recruitment Contacts", "Sources", "Collection Statistics"]).issubset(set(wb.sheetnames))


def test_airflow_dag_file_compiles():
    dag_file = Path(__file__).resolve().parents[1] / "airflow" / "dags" / "vietnam_jobs_dag.py"
    source = dag_file.read_text(encoding="utf-8")
    compile(source, str(dag_file), "exec")
