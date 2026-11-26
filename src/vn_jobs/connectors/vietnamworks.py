"""VietnamWorks public search API connector (ms.vietnamworks.com/job-search/v1.0/search)."""

from __future__ import annotations

import logging
from typing import Any, Dict, List

from vn_jobs.connectors.base import BasePortalConnector, ConnectorResult, build_normalized_job_record
from vn_jobs.email_discovery import extract_emails_from_text

logger = logging.getLogger(__name__)

VIETNAMWORKS_SEARCH_URL = "https://ms.vietnamworks.com/job-search/v1.0/search"

_WORKING_TYPE_MAP = {
    1: "Full-time",
    2: "Part-time",
    3: "Contract / Temporary",
    4: "Internship",
}


class VietnamWorksConnector(BasePortalConnector):
    source_id = "vietnamworks"
    source_name = "VietnamWorks"

    def collect(
        self,
        queries: List[str],
        *,
        max_pages: int = 5,
        start_page: int = 0,
        filter_target_roles: bool = True,
    ) -> ConnectorResult:
        collected: List[Dict[str, Any]] = []
        seen_ids = set()
        pages_fetched = 0

        try:
            for query in queries:
                for page in range(start_page, start_page + max_pages):
                    payload = {
                        "query": query,
                        "hitsPerPage": 50,
                        "page": page,
                    }
                    resp = self.http.post(VIETNAMWORKS_SEARCH_URL, json=payload, check_robots=False)
                    if not resp or resp.status_code != 200:
                        status_code = resp.status_code if resp else "no_response"
                        logger.warning("[VietnamWorks] query=%r page=%s status=%s", query, page, status_code)
                        break

                    pages_fetched += 1
                    body = resp.json()
                    items = body.get("data") or []
                    if not items:
                        break

                    for item in items:
                        jid = str(item.get("jobId") or "")
                        if not jid or jid in seen_ids:
                            continue
                        seen_ids.add(jid)

                        title = (item.get("jobTitle") or "").strip()
                        desc = item.get("jobDescription") or ""
                        req = item.get("jobRequirement") or ""
                        if not title or not self.matches_role_filter(title, f"{desc} {req}", enforce=filter_target_roles):
                            continue

                        locs = item.get("workingLocations") or []
                        addr = locs[0].get("address") if locs and isinstance(locs[0], dict) else item.get("address")
                        raw_loc = ", ".join(item.get("locations") or []) or addr or "Vietnam"

                        industries = [
                            ind.get("industryV3Name") or ind.get("industryV3NameVI")
                            for ind in (item.get("industriesV3") or [])
                            if isinstance(ind, dict)
                        ]
                        industry_str = ", ".join(x for x in industries if x) or None

                        email_candidates: List[str] = []
                        if item.get("emailAddress"):
                            email_candidates.extend(extract_emails_from_text(str(item["emailAddress"])))

                        exp_years = item.get("yearsOfExperience")
                        req_exp = f"{exp_years} years" if exp_years not in (None, "", 0) else None

                        record = build_normalized_job_record(
                            job_id=jid,
                            original_job_title=title,
                            company_name=item.get("companyName") or "Unknown Employer",
                            job_vacancy_url=item.get("jobUrl") or f"https://www.vietnamworks.com/job-{jid}-jv",
                            original_job_portal=self.source_name,
                            company_industry=industry_str,
                            company_description=item.get("companyProfile"),
                            complete_job_description=desc,
                            job_requirements=req,
                            required_experience=req_exp,
                            salary_min=item.get("salaryMin"),
                            salary_max=item.get("salaryMax"),
                            currency=item.get("salaryCurrency"),
                            salary_raw=item.get("prettySalary"),
                            employment_type=_WORKING_TYPE_MAP.get(item.get("typeWorkingId"), "Full-time"),
                            working_hours=item.get("workingDays"),
                            raw_location=raw_loc,
                            district_location=addr,
                            job_posting_date=item.get("approvedOn") or item.get("createdOn"),
                            application_deadline=item.get("expiredOn"),
                            company_website=item.get("website") or item.get("companyUrl"),
                            published_emails=email_candidates,
                            contact_person_name=item.get("contactName"),
                            company_size=item.get("companySize"),
                            raw_payload=item,
                        )
                        collected.append(record)

                    nb_pages = int((body.get("meta") or {}).get("nbPages") or 0)
                    if page + 1 >= nb_pages:
                        break

            return ConnectorResult(
                source_id=self.source_id,
                source_name=self.source_name,
                status="success",
                pages_fetched=pages_fetched,
                jobs=collected,
            )
        except Exception as exc:
            logger.error("[VietnamWorks] Collection error: %s", exc)
            return ConnectorResult(
                source_id=self.source_id,
                source_name=self.source_name,
                status="failed" if not collected else "success",
                pages_fetched=pages_fetched,
                jobs=collected,
                error_message=str(exc),
            )
