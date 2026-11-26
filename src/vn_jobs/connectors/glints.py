"""Glints Vietnam Next.js public search connector (__NEXT_DATA__ JSON)."""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from vn_jobs.connectors.base import BasePortalConnector, ConnectorResult, build_normalized_job_record

logger = logging.getLogger(__name__)


class GlintsConnector(BasePortalConnector):
    source_id = "glints"
    source_name = "Glints"

    def collect(
        self,
        queries: List[str],
        *,
        max_pages: int = 3,
        start_page: int = 1,
        filter_target_roles: bool = True,
    ) -> ConnectorResult:
        collected: List[Dict[str, Any]] = []
        seen_ids = set()
        pages_fetched = 0

        try:
            for query in queries:
                for page in range(start_page, start_page + max_pages):
                    url = (
                        f"https://glints.com/vn/opportunities/jobs/explore"
                        f"?country=VN&locationName=Vietnam&keyword={quote_plus(query)}&page={page}"
                    )
                    resp = self.http.get(url)
                    if not resp or resp.status_code != 200:
                        break

                    pages_fetched += 1
                    soup = BeautifulSoup(resp.text, "lxml")
                    next_data = soup.find("script", id="__NEXT_DATA__")
                    if not next_data or not next_data.string:
                        break

                    payload = json.loads(next_data.string)
                    jobs_in_page = (
                        payload.get("props", {})
                        .get("pageProps", {})
                        .get("initialJobs", {})
                        .get("jobsInPage", [])
                    )
                    if not jobs_in_page:
                        break

                    for item in jobs_in_page:
                        jid = str(item.get("id") or "")
                        if not jid or jid in seen_ids:
                            continue
                        seen_ids.add(jid)

                        title = (item.get("title") or "").strip()
                        if not title or not self.matches_role_filter(title, enforce=filter_target_roles):
                            continue

                        comp = item.get("company") or {}
                        comp_name = comp.get("name") or "Unknown Employer"
                        comp_ind = (comp.get("industry") or {}).get("name") if isinstance(comp.get("industry"), dict) else None
                        comp_size = comp.get("size")

                        loc = item.get("location") or {}
                        city_name = (
                            (loc.get("formattedName") or loc.get("name") or "")
                            if isinstance(loc, dict)
                            else ""
                        )
                        if not city_name and item.get("city"):
                            city_name = item["city"].get("name", "")

                        salaries = item.get("salaries") or []
                        sal_min = sal_max = sal_cur = None
                        if salaries and isinstance(salaries, list) and isinstance(salaries[0], dict):
                            sal_min = salaries[0].get("minAmount")
                            sal_max = salaries[0].get("maxAmount")
                            sal_cur = salaries[0].get("CurrencyCode") or salaries[0].get("currencyCode")

                        skills = [
                            (s.get("skill") or {}).get("name")
                            for s in (item.get("skills") or [])
                            if isinstance(s, dict)
                        ]
                        skills_txt = ", ".join(x for x in skills if x)

                        slug_title = "-".join(title.lower().split())
                        job_url = f"https://glints.com/vn/opportunities/jobs/{slug_title}/{jid}"

                        record = build_normalized_job_record(
                            job_id=jid,
                            original_job_title=title,
                            company_name=comp_name,
                            job_vacancy_url=job_url,
                            original_job_portal=self.source_name,
                            company_industry=comp_ind,
                            complete_job_description=f"Glints role: {title}. Skills: {skills_txt}".strip(),
                            required_qualifications=item.get("educationLevel"),
                            salary_min=sal_min,
                            salary_max=sal_max,
                            currency=sal_cur,
                            employment_type=item.get("type"),
                            raw_location=city_name or "Vietnam",
                            job_posting_date=item.get("createdAt"),
                            company_website=comp.get("website"),
                            company_size=str(comp_size) if comp_size else None,
                            raw_payload=item,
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
            logger.error("[Glints] Collection error: %s", exc)
            return ConnectorResult(
                source_id=self.source_id,
                source_name=self.source_name,
                status="failed" if not collected else "success",
                pages_fetched=pages_fetched,
                jobs=collected,
                error_message=str(exc),
            )
