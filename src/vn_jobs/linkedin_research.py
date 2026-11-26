"""Section 10: Public company website discovery, LinkedIn company verification, and HR contact research."""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from bs4 import BeautifulSoup
from rapidfuzz import fuzz
from sqlalchemy.orm import Session

from vn_jobs.config import Settings
from vn_jobs.deduplication import normalize_company_name
from vn_jobs.email_discovery import (
    DiscoveredEmail,
    EmailDiscoveryEngine,
    extract_clean_domain,
    extract_emails_from_text,
    map_discovered_emails_to_columns,
)
from vn_jobs.http_client import RateLimitedHttpClient
from vn_jobs.models import Company, CompanyContact, CompanyEmail, Job

logger = logging.getLogger(__name__)

LINKEDIN_COMPANY_RE = re.compile(r"https?://(?:[a-z]{2,3}\.)?linkedin\.com/company/([a-zA-Z0-9\-_%]+)", re.IGNORECASE)
LINKEDIN_PROFILE_RE = re.compile(r"https?://(?:[a-z]{2,3}\.)?linkedin\.com/in/([a-zA-Z0-9\-_%]+)", re.IGNORECASE)

RECRUITER_TITLES = (
    "HR Manager",
    "HR Executive",
    "HR Recruiter",
    "Talent Acquisition Specialist",
    "Recruitment Manager",
    "Talent Acquisition Manager",
    "Human Resources Director",
    "Hiring Manager",
    "Recruitment Specialist",
)


def extract_linkedin_links_from_html(html: str) -> Tuple[Optional[str], List[str]]:
    """Extract official LinkedIn company URL and public profile URLs linked on an employer's own page."""
    if not html:
        return None, []
    comp_match = LINKEDIN_COMPANY_RE.search(html)
    company_url = f"https://www.linkedin.com/company/{comp_match.group(1).strip('/')}" if comp_match else None
    profile_urls = []
    for m in LINKEDIN_PROFILE_RE.finditer(html):
        url = f"https://www.linkedin.com/in/{m.group(1).strip('/')}"
        if url not in profile_urls:
            profile_urls.append(url)
    return company_url, profile_urls


def verify_linkedin_company_match(
    *,
    company_name: str,
    official_domain: Optional[str],
    linkedin_company_url: Optional[str],
    linkedin_page_title: Optional[str] = None,
    linkedin_page_website: Optional[str] = None,
    linkedin_location: Optional[str] = None,
) -> Tuple[bool, str]:
    """
    Verify that a candidate LinkedIn company profile belongs to the target employer,
    not an unrelated namesake company.
    """
    if not linkedin_company_url:
        return False, "No LinkedIn Profile Found"

    norm_company = normalize_company_name(company_name)
    li_slug = linkedin_company_url.rstrip("/").split("/")[-1].replace("-", " ").lower()
    li_domain = extract_clean_domain(linkedin_page_website) if linkedin_page_website else None

    if official_domain and li_domain and official_domain == li_domain:
        return True, "Verified (Domain + LinkedIn Match)"

    title_norm = normalize_company_name(linkedin_page_title) if linkedin_page_title else li_slug
    name_score = fuzz.token_set_ratio(norm_company, title_norm) if norm_company and title_norm else 0
    loc_text = (linkedin_location or "").lower()
    is_vn = any(k in loc_text for k in ("vietnam", "việt nam", "ho chi minh", "hanoi", "hà nội", "da nang", "đà nẵng"))

    if name_score >= 85 and (is_vn or not linkedin_location):
        return True, "Verified (Name Match)"
    if name_score >= 70:
        return False, "Candidate (Needs Manual Verification)"
    return False, "Mismatch Risk (Skipped)"


class CompanyIntelligenceEnricher:
    """
    For every company discovered in job vacancies:
      1. Inspect its official website / career page / contact page (robots-compliant).
      2. Extract publicly published HR / recruitment / careers / jobs / TA emails (never guessed).
      3. Extract and verify official LinkedIn company URL (from official website, SerpApi, or public page).
      4. Persist evidence URLs, verification status, CompanyContact, and CompanyEmail rows, and propagate to jobs.
    """

    def __init__(self, settings: Settings, http_client: RateLimitedHttpClient) -> None:
        self.settings = settings
        self.http = http_client
        self.email_engine = EmailDiscoveryEngine(http_client=http_client, enable_mx=settings.enable_mx_verification)

    def _search_linkedin_via_serpapi(self, company_name: str) -> Dict[str, Optional[str]]:
        """Optional SerpApi public search if SERPAPI_KEY is configured (never scrapes Google HTML)."""
        if not self.settings.serpapi_key:
            return {}
        try:
            resp = self.http.get(
                "https://serpapi.com/search.json",
                params={"q": f'"{company_name}" Vietnam site:linkedin.com/company', "api_key": self.settings.serpapi_key, "num": 3},
                check_robots=False,
            )
            if resp and resp.status_code == 200:
                for res in resp.json().get("organic_results", []):
                    link = res.get("link", "")
                    if "linkedin.com/company/" in link:
                        return {
                            "linkedin_company_url": link.split("?")[0],
                            "linkedin_title": res.get("title"),
                            "linkedin_snippet": res.get("snippet"),
                        }
        except Exception as exc:
            logger.debug("SerpApi LinkedIn lookup failed for %s: %s", company_name, exc)
        return {}

    def _inspect_public_linkedin_company_page(self, linkedin_url: str) -> Dict[str, Optional[str]]:
        """
        Attempt a single polite public GET on a LinkedIn company page only when unblocked.
        Never bypasses login/authwall (stops immediately on 403/429/999/authwall).
        """
        if not linkedin_url or not self.settings.enable_linkedin_research:
            return {}
        try:
            resp = self.http.get(linkedin_url, check_robots=False)
            if not resp or resp.status_code != 200 or "authwall" in str(resp.url).lower():
                return {}
            soup = BeautifulSoup(resp.text, "lxml")
            title_el = soup.select_one("h1, title")
            desc_el = soup.select_one("meta[name='description'], p[data-test-id='about-us__description']")
            title = title_el.get_text(" ", strip=True) if title_el else None
            desc = (desc_el.get("content") or desc_el.get_text(" ", strip=True)) if desc_el else None
            return {
                "linkedin_title": title,
                "linkedin_description": desc,
                "linkedin_careers_url": f"{linkedin_url.rstrip('/')}/jobs/",
            }
        except Exception:
            return {}

    def enrich_company(self, sess: Session, company: Company) -> Dict[str, Any]:
        """Enrich one Company row with official website crawl, emails, and LinkedIn verification."""
        discovered_emails: List[DiscoveredEmail] = []
        seen_emails = set()

        # 1. Seed from emails already found in jobs belonging to this company
        company_jobs = sess.query(Job).filter(Job.company_id == company.company_id).all()
        recruiter_name = None
        recruiter_title = None
        for job in company_jobs:
            if job.contact_person_name and not recruiter_name:
                recruiter_name = job.contact_person_name
                recruiter_title = job.contact_person_title or "HR / Recruitment Contact"
            raw_job_emails = [
                e for e in (
                    job.public_recruitment_email,
                    job.public_hr_email,
                    job.public_careers_email,
                    job.public_hiring_contact_email,
                    job.public_company_contact_email,
                )
                if e
            ]
            for item in self.email_engine.evaluate_emails(raw_job_emails, job.job_vacancy_url, company.official_domain):
                if item.email not in seen_emails:
                    seen_emails.add(item.email)
                    discovered_emails.append(item)

        # 2. Crawl employer's official website & career/contact pages if website exists
        career_page = company.official_career_page
        linkedin_url = company.linkedin_company_url
        linkedin_verified = company.linkedin_verified

        if self.settings.enable_website_email_discovery and company.official_website:
            found_career, site_emails = self.email_engine.crawl_company_public_pages(
                company.official_website,
                official_domain=company.official_domain,
                max_pages=3,
            )
            if found_career and not career_page:
                career_page = found_career
            for item in site_emails:
                if item.email not in seen_emails:
                    seen_emails.add(item.email)
                    discovered_emails.append(item)

            # Check homepage for official LinkedIn company badge link (highest verification trust)
            if not linkedin_url:
                try:
                    home = self.http.get(company.official_website)
                    if home and home.status_code == 200:
                        li_comp, _ = extract_linkedin_links_from_html(home.text)
                        if li_comp:
                            linkedin_url = li_comp
                            linkedin_verified = True
                except Exception:
                    pass

        # 3. Optional SerpApi public LinkedIn lookup if still missing
        li_meta: Dict[str, Optional[str]] = {}
        if not linkedin_url and self.settings.serpapi_key:
            li_meta = self._search_linkedin_via_serpapi(company.company_name)
            linkedin_url = li_meta.get("linkedin_company_url")

        if linkedin_url and not linkedin_verified:
            public_info = self._inspect_public_linkedin_company_page(linkedin_url)
            li_meta.update(public_info)
            linkedin_verified, ver_label = verify_linkedin_company_match(
                company_name=company.company_name,
                official_domain=company.official_domain,
                linkedin_company_url=linkedin_url,
                linkedin_page_title=li_meta.get("linkedin_title"),
                linkedin_location=company.current_province or "Vietnam",
            )
        elif linkedin_url and linkedin_verified:
            ver_label = "Verified (Official Website Link)"
        else:
            ver_label = "No Public LinkedIn Found"

        # 4. Update Company fields
        mapped = map_discovered_emails_to_columns(discovered_emails)
        if career_page:
            company.official_career_page = career_page
        if linkedin_url:
            company.linkedin_company_url = linkedin_url
            company.linkedin_careers_url = f"{linkedin_url.rstrip('/')}/jobs/"
            company.linkedin_verified = linkedin_verified
        if mapped["hr_email"] and not company.public_hr_email:
            company.public_hr_email = mapped["hr_email"]
        if mapped["recruitment_email"] and not company.public_recruitment_email:
            company.public_recruitment_email = mapped["recruitment_email"]
        if mapped["careers_email"] and not company.public_careers_email:
            company.public_careers_email = mapped["careers_email"]
        if discovered_emails:
            company.verification_status = mapped["verification_status"] or ver_label
        elif linkedin_verified:
            company.verification_status = ver_label
        company.updated_at = datetime.now(timezone.utc)

        # 5. Upsert CompanyEmail rows (supports multiple valid emails per company)
        existing_em_set = {
            row[0]
            for row in sess.query(CompanyEmail.email_address).filter(CompanyEmail.company_id == company.company_id).all()
        }
        for item in discovered_emails:
            if item.email not in existing_em_set:
                sess.add(
                    CompanyEmail(
                        company_id=company.company_id,
                        company_name=company.company_name,
                        official_domain=company.official_domain,
                        email_address=item.email,
                        email_type=item.email_type,
                        email_source_url=item.source_url,
                        is_domain_matched=item.is_domain_matched,
                        mx_valid=item.mx_valid,
                        verification_status=item.verification_status,
                    )
                )

        # 6. Upsert Section 10.E CompanyContact table
        contact_row = sess.query(CompanyContact).filter(CompanyContact.company_id == company.company_id).first()
        if not contact_row:
            contact_row = CompanyContact(company_id=company.company_id, company_name=company.company_name)
            sess.add(contact_row)

        contact_row.company_name = company.company_name
        contact_row.official_website = company.official_website
        contact_row.official_domain = company.official_domain
        contact_row.linkedin_company_url = company.linkedin_company_url
        contact_row.hr_email = mapped["hr_email"] or company.public_hr_email
        contact_row.recruitment_email = mapped["recruitment_email"] or company.public_recruitment_email
        contact_row.careers_email = mapped["careers_email"] or company.public_careers_email
        contact_row.jobs_email = mapped["jobs_email"]
        contact_row.talent_acquisition_email = mapped["talent_acquisition_email"]
        contact_row.general_company_email = mapped["general_company_email"]
        contact_row.public_recruiter_name = recruiter_name
        contact_row.recruiter_job_title = recruiter_title
        contact_row.email_source_url = mapped["email_source_url"]
        contact_row.email_type = mapped["email_type"]
        contact_row.verification_status = company.verification_status
        contact_row.discovery_date = datetime.now(timezone.utc)

        # 7. Propagate enriched website / career page / public emails back to linked jobs
        for job in company_jobs:
            if company.official_website and not job.company_website:
                job.company_website = company.official_website
            if company.official_career_page and not job.official_company_career_page:
                job.official_company_career_page = company.official_career_page
            if contact_row.recruitment_email and not job.public_recruitment_email:
                job.public_recruitment_email = contact_row.recruitment_email
            if contact_row.hr_email and not job.public_hr_email:
                job.public_hr_email = contact_row.hr_email
            if contact_row.careers_email and not job.public_careers_email:
                job.public_careers_email = contact_row.careers_email
            if (contact_row.jobs_email or contact_row.talent_acquisition_email) and not job.public_hiring_contact_email:
                job.public_hiring_contact_email = contact_row.talent_acquisition_email or contact_row.jobs_email
            if contact_row.general_company_email and not job.public_company_contact_email:
                job.public_company_contact_email = contact_row.general_company_email

        sess.flush()
        return {
            "company_id": company.company_id,
            "emails_found": len(discovered_emails),
            "linkedin_verified": company.linkedin_verified,
        }

    def enrich_companies_batch(self, sess: Session, limit: int = 200) -> Dict[str, int]:
        """Enrich unverified or newly discovered companies up to limit per run."""
        companies = (
            sess.query(Company)
            .filter((Company.official_website.is_not(None)) | (Company.verification_status == "Unverified"))
            .order_by(Company.updated_at.asc())
            .limit(limit)
            .all()
        )
        enriched = 0
        emails_total = 0
        linkedin_verified_count = 0
        for comp in companies:
            res = self.enrich_company(sess, comp)
            enriched += 1
            emails_total += res["emails_found"]
            if res["linkedin_verified"]:
                linkedin_verified_count += 1
        return {
            "companies_processed": enriched,
            "emails_discovered": emails_total,
            "linkedin_verified": linkedin_verified_count,
        }
