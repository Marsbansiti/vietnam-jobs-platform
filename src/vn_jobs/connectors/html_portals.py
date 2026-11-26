"""Unified HTML/JSON-LD & SSR portal connectors plus partner-gated portal adapters."""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote_plus, urljoin

from bs4 import BeautifulSoup

from vn_jobs.connectors.base import BasePortalConnector, ConnectorResult, build_normalized_job_record

logger = logging.getLogger(__name__)


def extract_json_ld_job_postings(html: str) -> List[Dict[str, Any]]:
    """Extract all Schema.org JobPosting objects from HTML script tags."""
    soup = BeautifulSoup(html, "lxml")
    results: List[Dict[str, Any]] = []
    for script in soup.find_all("script", type="application/ld+json"):
        raw = script.string or ""
        if "JobPosting" not in raw:
            continue
        try:
            parsed = json.loads(raw)
        except Exception:
            continue
        items = parsed if isinstance(parsed, list) else [parsed]
        for obj in items:
            if isinstance(obj, dict) and obj.get("@type") == "JobPosting":
                results.append(obj)
            elif isinstance(obj, dict) and isinstance(obj.get("@graph"), list):
                for node in obj["@graph"]:
                    if isinstance(node, dict) and node.get("@type") == "JobPosting":
                        results.append(node)
    return results


def _location_from_json_ld(ld: Dict[str, Any]) -> str:
    loc = ld.get("jobLocation")
    if isinstance(loc, list) and loc:
        loc = loc[0]
    if isinstance(loc, dict):
        addr = loc.get("address")
        if isinstance(addr, dict):
            parts = [addr.get("addressLocality"), addr.get("addressRegion"), addr.get("addressCountry")]
            return ", ".join(str(p) for p in parts if p) or "Vietnam"
        if isinstance(addr, str):
            return addr
    return "Vietnam"


class OneTwoThreeJobConnector(BasePortalConnector):
    """123job.vn public listing + JSON-LD detail connector."""

    source_id = "123job"
    source_name = "123Job"

    def collect(
        self,
        queries: List[str],
        *,
        max_pages: int = 2,
        start_page: int = 1,
        filter_target_roles: bool = True,
        max_details: int = 15,
    ) -> ConnectorResult:
        collected: List[Dict[str, Any]] = []
        seen_urls = set()
        pages_fetched = 0
        details_fetched = 0

        try:
            for query in queries:
                for page in range(start_page, start_page + max_pages):
                    url = f"https://123job.vn/tuyen-dung?q={quote_plus(query)}&page={page}"
                    resp = self.http.get(url)
                    if not resp or resp.status_code != 200:
                        break
                    pages_fetched += 1
                    soup = BeautifulSoup(resp.text, "lxml")
                    links = [a for a in soup.select("a[href*='/viec-lam/']")]
                    if not links:
                        break

                    for a in links:
                        job_url = urljoin("https://123job.vn", (a.get("href") or "").split("?")[0])
                        title = a.get_text(" ", strip=True)
                        if not title or len(title) < 3 or job_url in seen_urls:
                            continue
                        seen_urls.add(job_url)

                        if not self.matches_role_filter(title, enforce=filter_target_roles):
                            continue

                        ld: Dict[str, Any] = {}
                        if details_fetched < max_details:
                            det_resp = self.http.get(job_url)
                            if det_resp and det_resp.status_code == 200:
                                lds = extract_json_ld_job_postings(det_resp.text)
                                if lds:
                                    ld = lds[0]
                            details_fetched += 1

                        org = ld.get("hiringOrganization") if isinstance(ld.get("hiringOrganization"), dict) else {}
                        comp_name = org.get("name") or "Employer on 123Job"
                        jid = job_url.rstrip("/").split("-")[-1]

                        base_sal = ld.get("baseSalary") if isinstance(ld.get("baseSalary"), dict) else {}
                        sal_val = base_sal.get("value") if isinstance(base_sal.get("value"), dict) else {}

                        collected.append(
                            build_normalized_job_record(
                                job_id=jid,
                                original_job_title=ld.get("title") or title,
                                company_name=comp_name,
                                job_vacancy_url=job_url,
                                original_job_portal=self.source_name,
                                complete_job_description=ld.get("description") or title,
                                salary_min=sal_val.get("minValue"),
                                salary_max=sal_val.get("maxValue"),
                                currency=base_sal.get("currency"),
                                employment_type=str(ld.get("employmentType") or "Full-time"),
                                raw_location=_location_from_json_ld(ld),
                                job_posting_date=ld.get("datePosted"),
                                application_deadline=ld.get("validThrough"),
                                company_website=org.get("sameAs") or org.get("url"),
                                raw_payload=ld or {"title": title, "url": job_url},
                            )
                        )
            return ConnectorResult(
                source_id=self.source_id,
                source_name=self.source_name,
                status="success",
                pages_fetched=pages_fetched,
                jobs=collected,
            )
        except Exception as exc:
            return ConnectorResult(
                source_id=self.source_id,
                source_name=self.source_name,
                status="failed" if not collected else "success",
                pages_fetched=pages_fetched,
                jobs=collected,
                error_message=str(exc),
            )


class GenericHtmlPortalConnector(BasePortalConnector):
    """
    Uniform connector for accessible Vietnamese HTML & JSON-LD portals:
    CareerLink, ViecNgay, Vieclam24h, Ybox, Hoteljob, Cake, Joboko,
    HRchannels, Navigos Search, Tuổi Trẻ Việc Làm, CareerJet, Devwork, Viblo Jobs.
    """

    def __init__(
        self,
        settings,
        http_client,
        *,
        source_id: str,
        source_name: str,
        search_urls: List[str],
        link_patterns: Tuple[str, ...],
        base_url: str,
    ) -> None:
        super().__init__(settings, http_client)
        self.source_id = source_id
        self.source_name = source_name
        self.search_urls = search_urls
        self.link_patterns = link_patterns
        self.base_url = base_url

    def collect(
        self,
        queries: List[str],
        *,
        max_pages: int = 1,
        start_page: int = 1,
        filter_target_roles: bool = True,
    ) -> ConnectorResult:
        collected: List[Dict[str, Any]] = []
        seen_urls = set()
        pages_fetched = 0
        blocked_count = 0
        last_err: Optional[str] = None

        urls_to_scan: List[str] = []
        for template in self.search_urls:
            if "{query}" in template:
                for q in queries[:3]:
                    urls_to_scan.append(template.format(query=quote_plus(q)))
            else:
                urls_to_scan.append(template)

        for url in urls_to_scan:
            try:
                resp = self.http.get(url)
                if not resp:
                    continue
                if resp.status_code in (403, 429):
                    blocked_count += 1
                    last_err = f"HTTP {resp.status_code} (access restricted/rate-limited)"
                    continue
                if resp.status_code != 200:
                    last_err = f"HTTP {resp.status_code}"
                    continue

                pages_fetched += 1
                # 1. Extract any embedded Schema.org JobPosting JSON-LD directly on search/listing page
                for idx, ld in enumerate(extract_json_ld_job_postings(resp.text)):
                    title = str(ld.get("title") or "").strip()
                    job_url = str(ld.get("url") or f"{url}#ld-{idx}")
                    if not title or job_url in seen_urls:
                        continue
                    desc = str(ld.get("description") or "")
                    if not self.matches_role_filter(title, desc, enforce=filter_target_roles):
                        continue
                    seen_urls.add(job_url)
                    org = ld.get("hiringOrganization") if isinstance(ld.get("hiringOrganization"), dict) else {}
                    collected.append(
                        build_normalized_job_record(
                            job_id=f"{self.source_id}-{abs(hash(job_url)) % 10**10}",
                            original_job_title=title,
                            company_name=str(org.get("name") or f"Employer on {self.source_name}"),
                            job_vacancy_url=job_url,
                            original_job_portal=self.source_name,
                            complete_job_description=desc or title,
                            employment_type=str(ld.get("employmentType") or "Full-time"),
                            raw_location=_location_from_json_ld(ld),
                            job_posting_date=ld.get("datePosted"),
                            application_deadline=ld.get("validThrough"),
                            company_website=org.get("sameAs") or org.get("url"),
                            raw_payload=ld,
                        )
                    )

                # 2. Extract matching job card anchor links & detail context
                soup = BeautifulSoup(resp.text, "lxml")
                for a in soup.select("a[href]"):
                    href = (a.get("href") or "").strip()
                    if not any(pat in href for pat in self.link_patterns):
                        continue
                    title = a.get_text(" ", strip=True)
                    if not title or len(title) < 5 or len(title) > 160:
                        continue
                    job_url = urljoin(self.base_url, href.split("?")[0])
                    if job_url in seen_urls:
                        continue
                    if not self.matches_role_filter(title, enforce=filter_target_roles):
                        continue
                    seen_urls.add(job_url)

                    # Look for company / location hints in enclosing card container
                    parent = a.find_parent(["li", "article", "div"])
                    card_text = parent.get_text(" | ", strip=True) if parent else ""
                    comp_el = parent.select_one("[class*='company'], .employer, .company-name") if parent else None
                    comp_name = comp_el.get_text(" ", strip=True) if comp_el else f"Employer on {self.source_name}"

                    collected.append(
                        build_normalized_job_record(
                            job_id=f"{self.source_id}-{abs(hash(job_url)) % 10**10}",
                            original_job_title=title,
                            company_name=comp_name,
                            job_vacancy_url=job_url,
                            original_job_portal=self.source_name,
                            complete_job_description=card_text or title,
                            raw_location=card_text or "Vietnam",
                            raw_payload={"title": title, "url": job_url, "card_text": card_text[:400]},
                        )
                    )
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {exc}"
                logger.debug("[%s] Error fetching %s: %s", self.source_name, url, exc)

        status = "success"
        if not collected and blocked_count > 0:
            status = "blocked"
        elif not collected and pages_fetched == 0 and last_err:
            status = "failed"

        return ConnectorResult(
            source_id=self.source_id,
            source_name=self.source_name,
            status=status,
            pages_fetched=pages_fetched,
            jobs=collected,
            error_message=last_err if status != "success" else None,
        )


class PartnerGatedPortalConnector(BasePortalConnector):
    """
    Honest adapter for portals gated by WAF/Cloudflare or requiring official partner API tokens
    (TopCV, ITviec, JobsGO, Timviec365, MyWork, Timviecnhanh, JobStreet).
    Never bypasses Cloudflare/CAPTCHA/logins; checks public availability or uses configured partner tokens.
    """

    def __init__(self, settings, http_client, *, source_id: str, source_name: str, probe_url: str) -> None:
        super().__init__(settings, http_client)
        self.source_id = source_id
        self.source_name = source_name
        self.probe_url = probe_url

    def collect(
        self,
        queries: List[str],
        *,
        max_pages: int = 1,
        start_page: int = 1,
        filter_target_roles: bool = True,
    ) -> ConnectorResult:
        try:
            resp = self.http.get(self.probe_url)
            if not resp:
                return ConnectorResult(
                    source_id=self.source_id,
                    source_name=self.source_name,
                    status="skipped",
                    error_message="Disallowed by robots.txt",
                )
            if resp.status_code in (403, 429, 503):
                return ConnectorResult(
                    source_id=self.source_id,
                    source_name=self.source_name,
                    status="blocked",
                    error_message=f"HTTP {resp.status_code} WAF/Cloudflare/Partner API required (not bypassed)",
                )
            if resp.status_code == 200:
                lds = extract_json_ld_job_postings(resp.text)
                jobs = []
                for idx, ld in enumerate(lds):
                    title = str(ld.get("title") or "").strip()
                    if not title or not self.matches_role_filter(title, str(ld.get("description") or ""), enforce=filter_target_roles):
                        continue
                    org = ld.get("hiringOrganization") if isinstance(ld.get("hiringOrganization"), dict) else {}
                    jobs.append(
                        build_normalized_job_record(
                            job_id=f"{self.source_id}-{idx}",
                            original_job_title=title,
                            company_name=str(org.get("name") or f"Employer on {self.source_name}"),
                            job_vacancy_url=str(ld.get("url") or f"{self.probe_url}#job-{idx}"),
                            original_job_portal=self.source_name,
                            complete_job_description=str(ld.get("description") or title),
                            raw_location=_location_from_json_ld(ld),
                            company_website=org.get("sameAs") or org.get("url"),
                        )
                    )
                return ConnectorResult(
                    source_id=self.source_id,
                    source_name=self.source_name,
                    status="success",
                    pages_fetched=1,
                    jobs=jobs,
                )
            return ConnectorResult(
                source_id=self.source_id,
                source_name=self.source_name,
                status="skipped",
                error_message=f"HTTP {resp.status_code}",
            )
        except Exception as exc:
            return ConnectorResult(
                source_id=self.source_id,
                source_name=self.source_name,
                status="failed",
                error_message=f"{type(exc).__name__}: {exc}",
            )
