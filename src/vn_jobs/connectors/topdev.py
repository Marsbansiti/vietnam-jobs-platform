"""TopDev public REST API connector (api.topdev.vn/td/v2/jobs)."""

from __future__ import annotations

import logging
from typing import Any, Dict, List

from vn_jobs.connectors.base import BasePortalConnector, ConnectorResult, build_normalized_job_record

logger = logging.getLogger(__name__)

TOPDEV_API_URL = "https://api.topdev.vn/td/v2/jobs"


class TopDevConnector(BasePortalConnector):
    source_id = "topdev"
    source_name = "TopDev"

    def collect(
        self,
        queries: List[str],
        *,
        max_pages: int = 8,
        start_page: int = 1,
        filter_target_roles: bool = True,
    ) -> ConnectorResult:
        collected: List[Dict[str, Any]] = []
        seen_ids = set()
        pages_fetched = 0
        fields = (
            "id,title,company,addresses,salary,skills_arr,job_types_str,"
            "detail_url,published,requirements_arr,benefits,content"
        )

        try:
            for query in queries:
                for page in range(start_page, start_page + max_pages):
                    params = {
                        "fields[job]": fields,
                        "page": page,
                        "limit": 50,
                    }
                    if query:
                        params["q"] = query

                    resp = self.http.get(TOPDEV_API_URL, params=params, check_robots=False)
                    if not resp or resp.status_code != 200:
                        break

                    pages_fetched += 1
                    body = resp.json()
                    items = body.get("data") or []
                    if not items:
                        break

                    for item in items:
                        jid = str(item.get("id") or "")
                        if not jid or jid in seen_ids:
                            continue
                        seen_ids.add(jid)

                        title = (item.get("title") or "").strip()
                        content = item.get("content") or ""
                        reqs = item.get("requirements_arr") or []
                        req_text = " ".join(str(x) for x in reqs) if isinstance(reqs, list) else str(reqs or "")

                        if not title or not self.matches_role_filter(title, f"{content} {req_text}", enforce=filter_target_roles):
                            continue

                        comp = item.get("company") or {}
                        comp_name = comp.get("display_name") or comp.get("name") or "Unknown Employer"
                        comp_web = comp.get("website") or comp.get("company_website")
                        comp_size = comp.get("num_employees") or comp.get("company_size")
                        comp_ind = comp.get("industries_str") or comp.get("industry")

                        addrs = item.get("addresses") or {}
                        full_addrs = addrs.get("full_addresses") or []
                        region_list = addrs.get("address_region_list") or ""
                        raw_loc = region_list or (", ".join(full_addrs) if isinstance(full_addrs, list) and full_addrs else "Vietnam")

                        sal_obj = item.get("salary") or {}
                        sal_raw = sal_obj.get("value") if isinstance(sal_obj, dict) else str(sal_obj or "")
                        sal_min = sal_obj.get("min") if isinstance(sal_obj, dict) else None
                        sal_max = sal_obj.get("max") if isinstance(sal_obj, dict) else None
                        sal_cur = sal_obj.get("currency") if isinstance(sal_obj, dict) else None

                        pub = item.get("published") or {}
                        pub_date = pub.get("date") if isinstance(pub, dict) else None

                        skills = item.get("skills_arr") or []
                        skills_txt = ", ".join(str(s) for s in skills) if isinstance(skills, list) else ""
                        full_desc = f"{content}\nSkills: {skills_txt}".strip() if skills_txt else content

                        record = build_normalized_job_record(
                            job_id=jid,
                            original_job_title=title,
                            company_name=comp_name,
                            job_vacancy_url=item.get("detail_url") or f"https://topdev.vn/detail-jobs/{jid}",
                            original_job_portal=self.source_name,
                            company_industry=comp_ind,
                            company_description=comp.get("description") or comp.get("tagline"),
                            complete_job_description=full_desc,
                            job_requirements=req_text or None,
                            salary_min=sal_min,
                            salary_max=sal_max,
                            currency=sal_cur,
                            salary_raw=sal_raw,
                            employment_type=item.get("job_types_str") or "Full-time",
                            raw_location=raw_loc,
                            district_location=full_addrs[0] if isinstance(full_addrs, list) and full_addrs else None,
                            job_posting_date=pub_date,
                            company_website=comp_web,
                            company_size=str(comp_size) if comp_size else None,
                            raw_payload=item,
                        )
                        collected.append(record)

                    meta = body.get("meta") or {}
                    last_page = int(meta.get("last_page") or 1)
                    if page >= last_page:
                        break

            return ConnectorResult(
                source_id=self.source_id,
                source_name=self.source_name,
                status="success",
                pages_fetched=pages_fetched,
                jobs=collected,
            )
        except Exception as exc:
            logger.error("[TopDev] Collection error: %s", exc)
            return ConnectorResult(
                source_id=self.source_id,
                source_name=self.source_name,
                status="failed" if not collected else "success",
                pages_fetched=pages_fetched,
                jobs=collected,
                error_message=str(exc),
            )
