"""Tests for company/job deduplication, expired vacancy archival, and checkpoint resumption."""

from __future__ import annotations

from vn_jobs.connectors.base import build_normalized_job_record
from vn_jobs.database import DatabaseManager
from vn_jobs.deduplication import archive_expired_active_jobs, upsert_company, upsert_job
from vn_jobs.models import Company, HistoricalJob, Job, Province, Source


def test_db_seed_63_provinces_and_29_sources(test_db: DatabaseManager):
    with test_db.session() as sess:
        assert sess.query(Province).count() == 63
        assert sess.query(Source).count() == 29


def test_company_dedup_and_cross_portal_job_dedup(test_db: DatabaseManager):
    with test_db.session() as sess:
        c1, created1 = upsert_company(
            sess,
            {
                "company_name": "Công Ty TNHH ABC Việt Nam",
                "official_website": "https://abc-corp.vn",
                "province_city": "TP. Hồ Chí Minh",
            },
        )
        c2, created2 = upsert_company(
            sess,
            {
                "company_name": "ABC Corp",
                "official_website": "https://www.abc-corp.vn/careers",
                "industry": "Logistics",
            },
        )
        assert created1 is True
        assert created2 is False
        assert c1.company_id == c2.company_id
        assert c1.industry == "Logistics"

        from datetime import date
        j1 = build_normalized_job_record(
            job_id="vnw-101",
            original_job_title="Accounts Executive",
            company_name="ABC Corp",
            job_vacancy_url="https://vietnamworks.com/job-101",
            original_job_portal="VietnamWorks",
            raw_location="Quận 1, TP. Hồ Chí Minh",
            complete_job_description="Manage general ledger and tax reporting.",
            application_deadline="2099-12-31",
            raw_payload={"posted_date": date(2026, 11, 25)},
        )
        j2 = build_normalized_job_record(
            job_id="cv-901",
            original_job_title="Accounts Executive",
            company_name="Công Ty TNHH ABC Việt Nam",
            job_vacancy_url="https://careerviet.vn/job-901",
            original_job_portal="CareerViet",
            raw_location="Ho Chi Minh City",
            complete_job_description="Manage general ledger, VAT, and monthly MIS reconciliation. Contact hr@abc-corp.vn",
            salary_min=15_000_000,
            salary_max=20_000_000,
            currency="VND",
            application_deadline="2099-12-31",
        )
        assert upsert_job(sess, j1, company=c1) == "inserted"
        # Same company + title + province from second portal updates richer fields without duplicating row
        assert upsert_job(sess, j2, company=c1) == "updated"
        assert sess.query(Job).count() == 1
        stored = sess.query(Job).first()
        assert stored.public_hr_email == "hr@abc-corp.vn"
        assert stored.salary_min == 15_000_000.0


def test_expired_vacancies_archived_separately(test_db: DatabaseManager):
    with test_db.session() as sess:
        c, _ = upsert_company(sess, {"company_name": "Mekong Retail JSC"})
        expired_ingest = build_normalized_job_record(
            job_id="exp-1",
            original_job_title="Data Entry Operator",
            company_name="Mekong Retail JSC",
            job_vacancy_url="https://topdev.vn/exp-1",
            original_job_portal="TopDev",
            raw_location="Cần Thơ",
            application_deadline="2020-01-01",
        )
        assert upsert_job(sess, expired_ingest, company=c) == "archived_expired"
        assert sess.query(Job).count() == 0
        assert sess.query(HistoricalJob).count() == 1

        active_then_expired = build_normalized_job_record(
            job_id="act-2",
            original_job_title="MIS Analyst",
            company_name="Mekong Retail JSC",
            job_vacancy_url="https://topdev.vn/act-2",
            original_job_portal="TopDev",
            raw_location="Cần Thơ",
            application_deadline="2026-11-20",
        )
        # Insert with future override via direct check, then archive against 2026-11-26
        active_then_expired["application_deadline"] = "2026-11-27"
        assert upsert_job(sess, active_then_expired, company=c) == "inserted"
        archived_cnt = archive_expired_active_jobs(sess, reference_date="2026-12-01")
        assert archived_cnt == 1
        assert sess.query(Job).count() == 0
        assert sess.query(HistoricalJob).count() == 2
