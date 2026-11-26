"""Company-level and job-level deduplication plus incremental upsert & expired archival."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from rapidfuzz import fuzz
from sqlalchemy import or_
from sqlalchemy.orm import Session

from vn_jobs.email_discovery import extract_clean_domain
from vn_jobs.models import Company, CompanyContact, CompanyEmail, HistoricalJob, Job
from vn_jobs.normalizer import compute_completeness_score, is_deadline_expired
from vn_jobs.provinces import strip_vietnamese_accents

# Vietnamese + English corporate legal suffix normalizer
_COMPANY_SUFFIX_RE = re.compile(
    r"\b(cong ty|cty|tnhh|co phan|cp|mtv|mot thanh vien|tap doan|thuong mai|dich vu|san xuat|"
    r"dau tu|phat trien|quoc te|viet nam|vietnam|vn|co|ltd|limited|llc|inc|corp|corporation|"
    r"jsc|joint stock company|company|group|holdings|pte)\b",
    re.IGNORECASE,
)


def normalize_company_name(name: Optional[str]) -> str:
    """Produce canonical accent-stripped corporate name without legal entity boilerplate."""
    if not name:
        return ""
    plain = strip_vietnamese_accents(name)
    plain = _COMPANY_SUFFIX_RE.sub(" ", plain)
    plain = re.sub(r"[^a-z0-9\s]", " ", plain)
    return " ".join(plain.split())


def normalize_title_for_dedup(title: Optional[str]) -> str:
    if not title:
        return ""
    plain = strip_vietnamese_accents(title)
    plain = re.sub(r"\(.*?\)|\[.*?\]", " ", plain)
    plain = re.sub(r"\b(tuyen gap|gap|urgent|hot|moi|new|fulltime|parttime)\b", " ", plain)
    plain = re.sub(r"[^a-z0-9\s]", " ", plain)
    return " ".join(plain.split())


def compute_job_dedup_hash(company_name: str, title: str, current_province: Optional[str]) -> str:
    """Deterministic SHA-256 fingerprint across portals for identical job postings."""
    c = normalize_company_name(company_name) or strip_vietnamese_accents(company_name)
    t = normalize_title_for_dedup(title)
    p = strip_vietnamese_accents(current_province or "vietnam")
    key = f"{c}|{t}|{p}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def upsert_company(sess: Session, data: Dict[str, Any]) -> Tuple[Company, bool]:
    """
    Deduplicate and upsert a company by:
      1. official_domain
      2. linkedin_company_url
      3. tax_code_mst
      4. normalized_name (exact or high-confidence fuzzy match)
    Returns (Company, created_new).
    """
    raw_name = (data.get("company_name") or "").strip() or "Unknown Employer"
    norm_name = normalize_company_name(raw_name) or strip_vietnamese_accents(raw_name) or raw_name.lower()
    website = data.get("official_website")
    domain = data.get("official_domain") or extract_clean_domain(website)
    linkedin_url = data.get("linkedin_company_url")
    mst = data.get("tax_code_mst")

    conditions = []
    if domain:
        conditions.append(Company.official_domain == domain)
    if linkedin_url:
        conditions.append(Company.linkedin_company_url == linkedin_url)
    if mst:
        conditions.append(Company.tax_code_mst == mst)
    if norm_name:
        conditions.append(Company.normalized_name == norm_name)

    existing: Optional[Company] = None
    if conditions:
        existing = sess.query(Company).filter(or_(*conditions)).first()

    # Fuzzy check when exact match misses and name is sufficiently descriptive
    if not existing and len(norm_name) >= 5:
        prefix = norm_name[:4]
        candidates = sess.query(Company).filter(Company.normalized_name.like(f"{prefix}%")).limit(25).all()
        for cand in candidates:
            if fuzz.token_sort_ratio(norm_name, cand.normalized_name) >= 92:
                # Never merge two companies with explicitly different verified domains
                if domain and cand.official_domain and domain != cand.official_domain:
                    continue
                existing = cand
                break

    if existing:
        # Preserve richer non-null fields
        updatable = (
            "official_website", "official_domain", "tax_code_mst", "industry",
            "company_description", "company_size", "province_city", "historical_province",
            "current_province", "province_code", "address", "official_career_page",
            "linkedin_company_url", "linkedin_careers_url", "public_hr_email",
            "public_recruitment_email", "public_careers_email", "published_business_contact",
            "source_portal",
        )
        for field in updatable:
            incoming_val = data.get(field)
            if incoming_val and not getattr(existing, field):
                setattr(existing, field, incoming_val)
        if data.get("linkedin_verified"):
            existing.linkedin_verified = True
        if data.get("verification_status") and existing.verification_status == "Unverified":
            existing.verification_status = data["verification_status"]
        existing.updated_at = datetime.now(timezone.utc)
        return existing, False

    company = Company(
        company_name=raw_name,
        normalized_name=norm_name,
        tax_code_mst=mst,
        official_website=website,
        official_domain=domain,
        industry=data.get("industry"),
        company_description=data.get("company_description"),
        company_size=data.get("company_size"),
        province_city=data.get("province_city"),
        historical_province=data.get("historical_province"),
        current_province=data.get("current_province"),
        province_code=data.get("province_code"),
        address=data.get("address"),
        official_career_page=data.get("official_career_page"),
        linkedin_company_url=linkedin_url,
        linkedin_careers_url=data.get("linkedin_careers_url"),
        linkedin_verified=bool(data.get("linkedin_verified", False)),
        public_hr_email=data.get("public_hr_email"),
        public_recruitment_email=data.get("public_recruitment_email"),
        public_careers_email=data.get("public_careers_email"),
        published_business_contact=data.get("published_business_contact"),
        verification_status=data.get("verification_status") or "Unverified",
        source_portal=data.get("source_portal"),
    )
    sess.add(company)
    sess.flush()
    return company, True


def upsert_job(sess: Session, job_data: Dict[str, Any], company: Optional[Company] = None) -> str:
    """
    Insert or update a vacancy with cross-portal deduplication.
    Routes expired jobs into historical_jobs automatically.
    Returns one of: 'inserted', 'updated', 'duplicate_skipped', 'archived_expired'.
    """
    deadline = job_data.get("application_deadline")
    dedup_hash = job_data["dedup_hash"]
    vacancy_url = job_data["job_vacancy_url"]

    if is_deadline_expired(deadline):
        existing_hist = (
            sess.query(HistoricalJob)
            .filter(or_(HistoricalJob.dedup_hash == dedup_hash, HistoricalJob.job_vacancy_url == vacancy_url))
            .first()
        )
        if existing_hist:
            return "duplicate_skipped"
        sess.add(
            HistoricalJob(
                job_id=str(job_data["job_id"]),
                dedup_hash=dedup_hash,
                original_job_title=job_data["original_job_title"],
                vietnamese_job_title=job_data["vietnamese_job_title"],
                english_normalized_job_title=job_data["english_normalized_job_title"],
                job_category=job_data["job_category"],
                company_id=company.company_id if company else None,
                company_name=job_data["company_name"],
                province_city=job_data.get("province_city"),
                job_posting_date=job_data.get("job_posting_date"),
                application_deadline=deadline,
                job_vacancy_url=vacancy_url,
                original_job_portal=job_data["original_job_portal"],
                complete_job_description=job_data.get("complete_job_description"),
                archived_reason="expired_deadline_on_ingest",
            )
        )
        sess.flush()
        return "archived_expired"

    incoming_score = compute_completeness_score(job_data)
    existing = (
        sess.query(Job)
        .filter(or_(Job.job_vacancy_url == vacancy_url, Job.dedup_hash == dedup_hash))
        .first()
    )

    if not existing:
        # Cross-portal fuzzy title check inside same company + province
        if company and job_data.get("current_province"):
            same_comp_jobs = (
                sess.query(Job)
                .filter(Job.company_id == company.company_id, Job.current_province == job_data["current_province"])
                .limit(30)
                .all()
            )
            norm_in = normalize_title_for_dedup(job_data["original_job_title"])
            for cand in same_comp_jobs:
                if fuzz.token_sort_ratio(norm_in, normalize_title_for_dedup(cand.original_job_title)) >= 90:
                    existing = cand
                    break

    if existing:
        existing.last_seen_at = datetime.now(timezone.utc)
        # Keep the richer record or backfill missing fields
        changed = False
        backfill_fields = (
            "company_industry", "company_description", "complete_job_description",
            "job_requirements", "required_qualifications", "required_experience",
            "salary_min", "salary_max", "currency", "salary_raw",
            "employment_type", "working_hours", "district_location",
            "job_posting_date", "application_deadline", "company_website",
            "official_company_career_page", "public_recruitment_email",
            "public_hr_email", "public_careers_email", "public_hiring_contact_email",
            "public_company_contact_email", "contact_person_name", "contact_person_title",
        )
        for field in backfill_fields:
            val = job_data.get(field)
            if val is not None and str(val).strip() != "":
                cur = getattr(existing, field)
                if cur is None or str(cur).strip() == "" or (incoming_score > existing.completeness_score and field in ("complete_job_description", "job_requirements")):
                    setattr(existing, field, val)
                    changed = True
        if incoming_score > existing.completeness_score:
            existing.completeness_score = incoming_score
        return "updated" if changed else "duplicate_skipped"

    raw_payload = job_data.get("raw_payload_json")
    if isinstance(raw_payload, (dict, list)):
        raw_payload = json.dumps(raw_payload, ensure_ascii=False, default=str)

    new_job = Job(
        job_id=str(job_data["job_id"]),
        dedup_hash=dedup_hash,
        original_job_title=job_data["original_job_title"],
        vietnamese_job_title=job_data["vietnamese_job_title"],
        english_normalized_job_title=job_data["english_normalized_job_title"],
        job_category=job_data["job_category"],
        related_job_keywords=job_data.get("related_job_keywords"),
        company_id=company.company_id if company else None,
        company_name=job_data["company_name"],
        company_industry=job_data.get("company_industry"),
        company_description=job_data.get("company_description"),
        complete_job_description=job_data.get("complete_job_description"),
        job_requirements=job_data.get("job_requirements"),
        required_qualifications=job_data.get("required_qualifications"),
        required_experience=job_data.get("required_experience"),
        salary_min=job_data.get("salary_min"),
        salary_max=job_data.get("salary_max"),
        currency=job_data.get("currency"),
        salary_raw=job_data.get("salary_raw"),
        employment_type=job_data.get("employment_type"),
        working_hours=job_data.get("working_hours"),
        province_city=job_data.get("province_city"),
        historical_province=job_data.get("historical_province"),
        current_province=job_data.get("current_province"),
        province_code=job_data.get("province_code"),
        district_location=job_data.get("district_location"),
        job_posting_date=job_data.get("job_posting_date"),
        application_deadline=deadline,
        job_vacancy_url=vacancy_url,
        original_job_portal=job_data["original_job_portal"],
        company_website=job_data.get("company_website"),
        official_company_career_page=job_data.get("official_company_career_page"),
        public_recruitment_email=job_data.get("public_recruitment_email"),
        public_hr_email=job_data.get("public_hr_email"),
        public_careers_email=job_data.get("public_careers_email"),
        public_hiring_contact_email=job_data.get("public_hiring_contact_email"),
        public_company_contact_email=job_data.get("public_company_contact_email"),
        contact_person_name=job_data.get("contact_person_name"),
        contact_person_title=job_data.get("contact_person_title"),
        completeness_score=incoming_score,
        is_active=True,
        raw_payload_json=raw_payload,
    )
    sess.add(new_job)
    sess.flush()
    return "inserted"


def archive_expired_active_jobs(sess: Session, reference_date: Optional[str] = None) -> int:
    """Move active jobs whose application_deadline has passed into historical_jobs."""
    active_jobs = sess.query(Job).filter(Job.is_active == True, Job.application_deadline.is_not(None)).all()
    archived = 0
    for job in active_jobs:
        if is_deadline_expired(job.application_deadline, reference_date=reference_date):
            sess.add(
                HistoricalJob(
                    archived_from_job_id=job.id,
                    job_id=job.job_id,
                    dedup_hash=job.dedup_hash,
                    original_job_title=job.original_job_title,
                    vietnamese_job_title=job.vietnamese_job_title,
                    english_normalized_job_title=job.english_normalized_job_title,
                    job_category=job.job_category,
                    company_id=job.company_id,
                    company_name=job.company_name,
                    province_city=job.province_city,
                    job_posting_date=job.job_posting_date,
                    application_deadline=job.application_deadline,
                    job_vacancy_url=job.job_vacancy_url,
                    original_job_portal=job.original_job_portal,
                    complete_job_description=job.complete_job_description,
                    archived_reason="expired_deadline",
                )
            )
            sess.delete(job)
            archived += 1
    if archived:
        sess.flush()
    return archived
