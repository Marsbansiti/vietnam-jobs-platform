"""Base portal connector and unified job record builder."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from bs4 import BeautifulSoup

from vn_jobs.config import Settings
from vn_jobs.deduplication import compute_job_dedup_hash
from vn_jobs.email_discovery import extract_clean_domain, extract_emails_from_text, classify_email_type
from vn_jobs.http_client import RateLimitedHttpClient
from vn_jobs.normalizer import extract_experience_text, normalize_date, normalize_salary
from vn_jobs.provinces import resolve_province
from vn_jobs.translator import is_relevant_target_role, translate_and_normalize_title

logger = logging.getLogger(__name__)


def strip_html(html_or_text: Optional[str]) -> str:
    if not html_or_text:
        return ""
    if "<" not in html_or_text:
        return " ".join(html_or_text.split())
    soup = BeautifulSoup(html_or_text, "lxml")
    return " ".join(soup.get_text(" ", strip=True).split())


def build_normalized_job_record(
    *,
    job_id: str,
    original_job_title: str,
    company_name: str,
    job_vacancy_url: str,
    original_job_portal: str,
    company_industry: Optional[str] = None,
    company_description: Optional[str] = None,
    complete_job_description: Optional[str] = None,
    job_requirements: Optional[str] = None,
    required_qualifications: Optional[str] = None,
    required_experience: Optional[str] = None,
    salary_min: Optional[float] = None,
    salary_max: Optional[float] = None,
    currency: Optional[str] = None,
    salary_raw: Optional[str] = None,
    employment_type: Optional[str] = None,
    working_hours: Optional[str] = None,
    raw_location: Optional[str] = None,
    district_location: Optional[str] = None,
    job_posting_date: Optional[str] = None,
    application_deadline: Optional[str] = None,
    company_website: Optional[str] = None,
    official_company_career_page: Optional[str] = None,
    published_emails: Optional[List[str]] = None,
    contact_person_name: Optional[str] = None,
    contact_person_title: Optional[str] = None,
    company_size: Optional[str] = None,
    raw_payload: Optional[Any] = None,
) -> Dict[str, Any]:
    """Normalize a raw portal listing into the canonical database schema."""
    desc_clean = strip_html(complete_job_description)
    req_clean = strip_html(job_requirements)
    comp_desc_clean = strip_html(company_description)

    translated = translate_and_normalize_title(original_job_title, description=f"{desc_clean} {req_clean}")
    prov = resolve_province(raw_location)
    sal = normalize_salary(salary_min=salary_min, salary_max=salary_max, currency=currency, salary_raw=salary_raw)

    # Extract only publicly visible emails from text/payload (never guessed)
    combined_text = f"{desc_clean}\n{req_clean}\n{comp_desc_clean}"
    found_emails = list(published_emails or []) + extract_emails_from_text(combined_text)
    dedup_emails = []
    for em in found_emails:
        em_clean = em.strip().lower()
        if em_clean and "@" in em_clean and em_clean not in dedup_emails:
            dedup_emails.append(em_clean)

    email_slots: Dict[str, Optional[str]] = {
        "public_recruitment_email": None,
        "public_hr_email": None,
        "public_careers_email": None,
        "public_hiring_contact_email": None,
        "public_company_contact_email": None,
    }
    for em in dedup_emails:
        etype = classify_email_type(em)
        if etype == "recruitment" and not email_slots["public_recruitment_email"]:
            email_slots["public_recruitment_email"] = em
        elif etype == "hr" and not email_slots["public_hr_email"]:
            email_slots["public_hr_email"] = em
        elif etype == "careers" and not email_slots["public_careers_email"]:
            email_slots["public_careers_email"] = em
        elif etype in ("jobs", "talent_acquisition") and not email_slots["public_hiring_contact_email"]:
            email_slots["public_hiring_contact_email"] = em
        elif not email_slots["public_company_contact_email"]:
            email_slots["public_company_contact_email"] = em

    clean_website = company_website.strip() if company_website and extract_clean_domain(company_website) else None
    clean_career = official_company_career_page.strip() if official_company_career_page else None

    dedup_hash = compute_job_dedup_hash(
        company_name=company_name,
        title=original_job_title,
        current_province=prov["current_province"] or raw_location,
    )

    return {
        "job_id": str(job_id),
        "dedup_hash": dedup_hash,
        "original_job_title": translated["original_job_title"],
        "vietnamese_job_title": translated["vietnamese_job_title"],
        "english_normalized_job_title": translated["english_normalized_job_title"],
        "job_category": translated["job_category"],
        "related_job_keywords": translated["related_job_keywords"],
        "company_name": company_name.strip() or "Unknown Employer",
        "company_industry": company_industry,
        "company_description": comp_desc_clean or None,
        "company_size": company_size,
        "complete_job_description": desc_clean or None,
        "job_requirements": req_clean or None,
        "required_qualifications": required_qualifications,
        "required_experience": required_experience or extract_experience_text(req_clean or desc_clean),
        "salary_min": sal["salary_min"],
        "salary_max": sal["salary_max"],
        "currency": sal["currency"],
        "salary_raw": sal["salary_raw"],
        "employment_type": employment_type,
        "working_hours": working_hours,
        "province_city": prov["province_city"],
        "historical_province": prov["historical_province"],
        "current_province": prov["current_province"],
        "province_code": prov["province_code"],
        "district_location": district_location,
        "job_posting_date": normalize_date(job_posting_date),
        "application_deadline": normalize_date(application_deadline),
        "job_vacancy_url": job_vacancy_url.strip(),
        "original_job_portal": original_job_portal,
        "company_website": clean_website,
        "official_company_career_page": clean_career,
        **email_slots,
        "contact_person_name": contact_person_name.strip() if contact_person_name else None,
        "contact_person_title": contact_person_title.strip() if contact_person_title else None,
        "raw_payload_json": raw_payload,
    }


@dataclass
class ConnectorResult:
    source_id: str
    source_name: str
    status: str  # success | skipped | blocked | failed
    pages_fetched: int = 0
    jobs: List[Dict[str, Any]] = field(default_factory=list)
    error_message: Optional[str] = None


class BasePortalConnector(ABC):
    source_id: str
    source_name: str

    def __init__(self, settings: Settings, http_client: RateLimitedHttpClient) -> None:
        self.settings = settings
        self.http = http_client

    @abstractmethod
    def collect(
        self,
        queries: List[str],
        *,
        max_pages: int = 3,
        start_page: int = 0,
        filter_target_roles: bool = True,
    ) -> ConnectorResult:
        raise NotImplementedError

    @staticmethod
    def matches_role_filter(title: str, desc: str = "", enforce: bool = True) -> bool:
        if not enforce:
            return True
        return is_relevant_target_role(title, desc)
