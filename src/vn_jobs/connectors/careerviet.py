"""CareerViet connector parsing public search cards and Schema.org JobPosting JSON-LD detail pages."""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from vn_jobs.connectors.base import BasePortalConnector, ConnectorResult, build_normalized_job_record

logger = logging.getLogger(__name__)


class CareerVietConnector(BasePortalConnector):
    source_id = "careerviet"
    source_name = "CareerViet"

    # Public Vietnamese category/keyword slugs accessible on careerviet.vn
    SEARCH_PATHS = (
        "/viec-lam/ke-toan-k-vi.html",
        "/viec-lam/tai-chinh-dau-tu-k-vi.html",
        "/viec-lam/hanh-chinh-thu-ky-k-vi.html",
        "/viec-lam/data-analyst-k-vi.html",
        "/viec-lam/business-analyst-k-vi.html",
        "/viec-lam/nhap-lieu-k-vi.html",
        "/viec-lam/excel-k-vi.html",
        "/viec-lam/bao-cao-k-vi.html",
    )

    def _parse_detail_json_ld(self, url: str) -> Dict[str, Any]:
        resp = self.http.get(url)
        if not resp or resp.status_code != 200:
            return {}
        soup = BeautifulSoup(resp.text, "lxml")
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string or "{}")
                if isinstance(data, dict) and data.get("@type") == "JobPosting":
                    return data
            except Exception:
                continue
        return {}

    def collect(
        self,
        queries: List[str],
        *,
        max_pages: int = 2,
        start_page: int = 1,
        filter_target_roles: bool = True,
        fetch_detail_pages: bool = True,
        max_details_per_run: int = 20,
    ) -> ConnectorResult:
        collected: List[Dict[str, Any]] = []
        seen_urls = set()
        pages_fetched = 0
        details_fetched = 0

        try:
            for base_path in self.SEARCH_PATHS:
                for page in range(start_page, start_page + max_pages):
                    suffix = base_path if page == 1 else base_path.replace("-vi.html", f"-trang-{page}-vi.html")
                    url = urljoin("https://careerviet.vn", suffix)
                    resp = self.http.get(url)
                    if not resp or resp.status_code != 200:
                        break

                    pages_fetched += 1
                    soup = BeautifulSoup(resp.text, "lxml")
                    cards = soup.select(".job-item")
                    if not cards:
                        break

                    for card in cards:
                        title_el = card.select_one("a.job_link, h2 a, h3 a")
                        if not title_el:
                            continue
                        title = title_el.get_text(" ", strip=True)
                        href = title_el.get("href") or ""
                        job_url = urljoin("https://careerviet.vn", href.split("?")[0])
                        if not title or job_url in seen_urls:
                            continue
                        seen_urls.add(job_url)

                        comp_el = card.select_one("a.company-name, .company-name")
                        company = comp_el.get_text(" ", strip=True) if comp_el else "Unknown Employer"
                        sal_el = card.select_one(".salary")
                        salary_raw = sal_el.get_text(" ", strip=True).replace("Lương:", "").strip() if sal_el else None
                        loc_el = card.select_one(".location")
                        raw_loc = loc_el.get_text(" ", strip=True) if loc_el else "Vietnam"
                        date_el = card.select_one(".time time, time")
                        post_date = date_el.get_text(" ", strip=True) if date_el else None

                        if not self.matches_role_filter(title, enforce=filter_target_roles):
                            continue

                        m_id = re.search(r"\.([A-Z0-9]+)\.html", job_url)
                        jid = m_id.group(1) if m_id else job_url[-16:]

                        ld: Dict[str, Any] = {}
                        if fetch_detail_pages and details_fetched < max_details_per_run:
                            ld = self._parse_detail_json_ld(job_url)
                            details_fetched += 1

                        org = ld.get("hiringOrganization") if isinstance(ld.get("hiringOrganization"), dict) else {}
                        comp_web = org.get("sameAs") or org.get("url")
                        desc = ld.get("description") or f"{title} at {company} ({raw_loc})"
                        req = ld.get("experienceRequirements")
                        qual = ld.get("qualifications") or ld.get("educationRequirements")
                        deadline = ld.get("validThrough")
                        posted = ld.get("datePosted") or post_date

                        record = build_normalized_job_record(
                            job_id=jid,
                            original_job_title=title,
                            company_name=company,
                            job_vacancy_url=job_url,
                            original_job_portal=self.source_name,
                            company_industry=ld.get("industry"),
                            complete_job_description=desc,
                            job_requirements=str(req) if req else None,
                            required_qualifications=str(qual) if qual else None,
                            salary_raw=salary_raw,
                            employment_type=str(ld.get("employmentType") or "Full-time"),
                            raw_location=raw_loc,
                            job_posting_date=posted,
                            application_deadline=deadline,
                            company_website=comp_web,
                            raw_payload=ld or {"title": title, "company": company, "salary": salary_raw, "location": raw_loc},
                        )
                        collected.append(record)

            return ConnectorResult(
                source_id=self.source_id,
                source_name=self.source_name,
                status="success",
                pages_fetched=pages_fetched,
                jobs=collected,
            )
        except Exception as exc:
            logger.error("[CareerViet] Collection error: %s", exc)
            return ConnectorResult(
                source_id=self.source_id,
                source_name=self.source_name,
                status="failed" if not collected else "success",
                pages_fetched=pages_fetched,
                jobs=collected,
                error_message=str(exc),
            )
