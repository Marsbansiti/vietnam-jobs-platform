"""Aggregator and feed connector via python-jobspy (Indeed Vietnam, Google Jobs Vietnam, etc.) plus Jooble/JSearch APIs."""

from __future__ import annotations

import logging
import math
from typing import Any, Dict, List, Optional

from jobspy import scrape_jobs

from vn_jobs.connectors.base import BasePortalConnector, ConnectorResult, build_normalized_job_record
from vn_jobs.email_discovery import extract_emails_from_text

logger = logging.getLogger(__name__)


def _clean_val(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, float) and math.isnan(val):
        return None
    txt = str(val).strip()
    return None if txt.lower() in ("nan", "none", "nat", "") else val


class JobSpyVietnamConnector(BasePortalConnector):
    """Collects Vietnam vacancies from Indeed Vietnam (and optionally Google Jobs) via python-jobspy."""

    def __init__(self, settings, http_client, site_name: str = "indeed", source_id: str = "indeed_vn", source_name: str = "Indeed Vietnam") -> None:
        super().__init__(settings, http_client)
        self.site_name = site_name
        self.source_id = source_id
        self.source_name = source_name

    def collect(
        self,
        queries: List[str],
        *,
        max_pages: int = 2,
        start_page: int = 1,
        filter_target_roles: bool = True,
        locations: Optional[List[str]] = None,
    ) -> ConnectorResult:
        collected: List[Dict[str, Any]] = []
        seen_urls = set()
        pages_fetched = 0
        loc_list = locations or ["Ho Chi Minh City", "Hanoi"]
        results_wanted = max(15, max_pages * 20)

        try:
            for query in queries[:4]:
                for loc in loc_list:
                    try:
                        kwargs: Dict[str, Any] = {
                            "site_name": [self.site_name],
                            "search_term": query,
                            "location": loc,
                            "results_wanted": results_wanted,
                            "country_indeed": "Vietnam",
                        }
                        if self.site_name == "google":
                            kwargs["google_search_term"] = f"{query} jobs in {loc}, Vietnam"
                        df = scrape_jobs(**kwargs)
                        pages_fetched += 1
                    except Exception as exc:
                        logger.warning("[%s] query=%r loc=%r failed: %s", self.source_name, query, loc, exc)
                        continue

                    if df is None or df.empty:
                        continue

                    for row in df.to_dict("records"):
                        url = _clean_val(row.get("job_url"))
                        title = _clean_val(row.get("title"))
                        if not url or not title or url in seen_urls:
                            continue
                        seen_urls.add(url)

                        desc = _clean_val(row.get("description")) or ""
                        if not self.matches_role_filter(title, desc, enforce=filter_target_roles):
                            continue

                        raw_emails = []
                        emails_col = _clean_val(row.get("emails"))
                        if emails_col:
                            raw_emails.extend(extract_emails_from_text(str(emails_col)))

                        comp_url = _clean_val(row.get("company_url_direct")) or _clean_val(row.get("company_url"))
                        jid = _clean_val(row.get("id")) or url.split("jk=")[-1][:32]

                        record = build_normalized_job_record(
                            job_id=str(jid),
                            original_job_title=title,
                            company_name=_clean_val(row.get("company")) or "Unknown Employer",
                            job_vacancy_url=url,
                            original_job_portal=self.source_name,
                            company_industry=_clean_val(row.get("company_industry")),
                            company_description=_clean_val(row.get("company_description")),
                            complete_job_description=desc or title,
                            required_experience=_clean_val(row.get("experience_range")),
                            salary_min=_clean_val(row.get("min_amount")),
                            salary_max=_clean_val(row.get("max_amount")),
                            currency=_clean_val(row.get("currency")),
                            employment_type=_clean_val(row.get("job_type")) or "Full-time",
                            raw_location=_clean_val(row.get("location")) or loc,
                            job_posting_date=_clean_val(row.get("date_posted")),
                            company_website=comp_url,
                            official_company_career_page=_clean_val(row.get("job_url_direct")),
                            published_emails=raw_emails,
                            company_size=_clean_val(row.get("company_num_employees")),
                            raw_payload={k: _clean_val(v) for k, v in row.items()},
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
            logger.error("[%s] Collection failed: %s", self.source_name, exc)
            return ConnectorResult(
                source_id=self.source_id,
                source_name=self.source_name,
                status="failed" if not collected else "success",
                pages_fetched=pages_fetched,
                jobs=collected,
                error_message=str(exc),
            )


class JoobleApiConnector(BasePortalConnector):
    """Official Jooble REST API connector (requires JOOBLE_API_KEY in .env)."""

    source_id = "jooble"
    source_name = "Jooble"

    def collect(
        self,
        queries: List[str],
        *,
        max_pages: int = 3,
        start_page: int = 1,
        filter_target_roles: bool = True,
    ) -> ConnectorResult:
        if not self.settings.jooble_api_key:
            return ConnectorResult(
                source_id=self.source_id,
                source_name=self.source_name,
                status="skipped",
                error_message="JOOBLE_API_KEY not configured",
            )

        collected: List[Dict[str, Any]] = []
        seen_urls = set()
        pages_fetched = 0
        endpoint = f"https://vn.jooble.org/api/{self.settings.jooble_api_key}"

        try:
            for query in queries:
                for page in range(start_page, start_page + max_pages):
                    resp = self.http.post(endpoint, json={"keywords": query, "location": "Vietnam", "page": page}, check_robots=False)
                    if not resp or resp.status_code != 200:
                        break
                    pages_fetched += 1
                    jobs = resp.json().get("jobs") or []
                    if not jobs:
                        break
                    for item in jobs:
                        url = item.get("link") or ""
                        title = (item.get("title") or "").strip()
                        if not url or not title or url in seen_urls:
                            continue
                        seen_urls.add(url)
                        snippet = item.get("snippet") or ""
                        if not self.matches_role_filter(title, snippet, enforce=filter_target_roles):
                            continue
                        collected.append(
                            build_normalized_job_record(
                                job_id=str(item.get("id") or url[-20:]),
                                original_job_title=title,
                                company_name=item.get("company") or "Unknown Employer",
                                job_vacancy_url=url,
                                original_job_portal=self.source_name,
                                complete_job_description=snippet,
                                salary_raw=item.get("salary"),
                                employment_type=item.get("type"),
                                raw_location=item.get("location") or "Vietnam",
                                job_posting_date=item.get("updated"),
                                raw_payload=item,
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
                status="failed",
                pages_fetched=pages_fetched,
                jobs=collected,
                error_message=str(exc),
            )
