"""Direct official company career-page collector & curated Vietnamese employer seed integration."""

from __future__ import annotations

import csv
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from vn_jobs.connectors.base import BasePortalConnector, ConnectorResult, build_normalized_job_record
from vn_jobs.connectors.html_portals import extract_json_ld_job_postings
from vn_jobs.email_discovery import extract_clean_domain, extract_emails_from_text

logger = logging.getLogger(__name__)

# Curated Vietnamese & multinational employers operating in Vietnam with public career pages / ATS feeds
CURATED_EMPLOYERS: Tuple[Dict[str, str], ...] = (
    {"company_name": "FPT Software", "industry": "Information Technology", "province": "Hà Nội", "website": "https://fptsoftware.com", "career_url": "https://career.fpt-software.com/jobs"},
    {"company_name": "VNG Corporation", "industry": "Technology & Digital Services", "province": "TP. Hồ Chí Minh", "website": "https://www.vng.com.vn", "career_url": "https://www.vng.com.vn/careers"},
    {"company_name": "Viettel Group", "industry": "Telecommunications & Technology", "province": "Hà Nội", "website": "https://viettel.com.vn", "career_url": "https://tuyendung.viettel.vn"},
    {"company_name": "Techcombank", "industry": "Banking & Financial Services", "province": "Hà Nội", "website": "https://techcombank.com", "career_url": "https://techcombankjobs.com"},
    {"company_name": "VPBank", "industry": "Banking & Financial Services", "province": "Hà Nội", "website": "https://www.vpbank.com.vn", "career_url": "https://tuyendung.vpbank.com.vn"},
    {"company_name": "Masan Group", "industry": "Consumer Goods & Retail", "province": "TP. Hồ Chí Minh", "website": "https://www.masangroup.com", "career_url": "https://careers.masangroup.com"},
    {"company_name": "Vinamilk", "industry": "Manufacturing & FMCG", "province": "TP. Hồ Chí Minh", "website": "https://www.vinamilk.com.vn", "career_url": "https://www.vinamilk.com.vn/vi/tuyen-dung"},
    {"company_name": "Momo (M_Service)", "industry": "Fintech", "province": "TP. Hồ Chí Minh", "website": "https://momo.vn", "career_url": "https://momo.careers"},
    {"company_name": "Shopee Vietnam", "industry": "E-Commerce", "province": "TP. Hồ Chí Minh", "website": "https://shopee.vn", "career_url": "https://careers.shopee.vn/jobs"},
    {"company_name": "Grab Vietnam", "industry": "Technology & Logistics", "province": "TP. Hồ Chí Minh", "website": "https://www.grab.com/vn", "career_url": "https://grab.careers/jobs/?location=Vietnam"},
    {"company_name": "KPMG Vietnam", "industry": "Accounting & Auditing", "province": "TP. Hồ Chí Minh", "website": "https://kpmg.com/vn/en/home.html", "career_url": "https://kpmg.com/vn/en/home/careers.html"},
    {"company_name": "PwC Vietnam", "industry": "Accounting & Auditing", "province": "TP. Hồ Chí Minh", "website": "https://www.pwc.com/vn/en.html", "career_url": "https://www.pwc.com/vn/en/careers.html"},
    {"company_name": "Deloitte Vietnam", "industry": "Accounting & Advisory", "province": "Hà Nội", "website": "https://www2.deloitte.com/vn/en.html", "career_url": "https://www2.deloitte.com/vn/en/careers/careers.html"},
    {"company_name": "EY Vietnam", "industry": "Accounting & Advisory", "province": "TP. Hồ Chí Minh", "website": "https://www.ey.com/en_vn", "career_url": "https://www.ey.com/en_vn/careers"},
    {"company_name": "Bosch Global Software Technologies Vietnam", "industry": "Manufacturing & Technology", "province": "TP. Hồ Chí Minh", "website": "https://www.bosch.com.vn", "career_url": "https://www.bosch.com.vn/careers/"},
    {"company_name": "Intel Products Vietnam", "industry": "Semiconductor Manufacturing", "province": "TP. Hồ Chí Minh", "website": "https://www.intel.vn", "career_url": "https://jobs.intel.com/en/location/vietnam-jobs/599/1562822/2"},
    {"company_name": "Samsung Vietnam", "industry": "Electronics Manufacturing", "province": "Bắc Ninh", "website": "https://www.samsung.com/vn", "career_url": "https://www.samsungcareers.com.vn"},
    {"company_name": "Gemadept Corporation", "industry": "Logistics & Port Operations", "province": "TP. Hồ Chí Minh", "website": "https://www.gemadept.com.vn", "career_url": "https://www.gemadept.com.vn/tuyen-dung"},
    {"company_name": "Mobile World (MWG)", "industry": "Retail", "province": "TP. Hồ Chí Minh", "website": "https://mwg.vn", "career_url": "https://vieclam.thegioididong.com"},
    {"company_name": "FPT IS", "industry": "Technology & Outsourcing", "province": "Hà Nội", "website": "https://fpt-is.com", "career_url": "https://tuyendung.fpt.com"},
)


class CompanyCareerPagesConnector(BasePortalConnector):
    """Crawls permitted official employer career pages for Schema.org JobPosting & job links."""

    source_id = "company_career_pages"
    source_name = "Official Company Career Pages"

    def collect(
        self,
        queries: List[str],
        *,
        max_pages: int = 1,
        start_page: int = 1,
        filter_target_roles: bool = True,
        max_employers: int = 12,
    ) -> ConnectorResult:
        collected: List[Dict[str, Any]] = []
        seen_urls = set()
        pages_fetched = 0

        for emp in CURATED_EMPLOYERS[:max_employers]:
            career_url = emp["career_url"]
            try:
                resp = self.http.get(career_url)
                if not resp or resp.status_code != 200:
                    continue
                pages_fetched += 1
                page_emails = extract_emails_from_text(resp.text)

                # 1. Extract Schema.org JobPosting JSON-LD if published
                for idx, ld in enumerate(extract_json_ld_job_postings(resp.text)):
                    title = str(ld.get("title") or "").strip()
                    jurl = str(ld.get("url") or f"{career_url}#job-{idx}")
                    if not title or jurl in seen_urls:
                        continue
                    desc = str(ld.get("description") or "")
                    if not self.matches_role_filter(title, desc, enforce=filter_target_roles):
                        continue
                    seen_urls.add(jurl)
                    collected.append(
                        build_normalized_job_record(
                            job_id=f"career-{abs(hash(jurl)) % 10**10}",
                            original_job_title=title,
                            company_name=emp["company_name"],
                            job_vacancy_url=jurl,
                            original_job_portal=self.source_name,
                            company_industry=emp["industry"],
                            complete_job_description=desc or title,
                            raw_location=emp["province"],
                            job_posting_date=ld.get("datePosted"),
                            application_deadline=ld.get("validThrough"),
                            company_website=emp["website"],
                            official_company_career_page=career_url,
                            published_emails=page_emails,
                            raw_payload=ld,
                        )
                    )

                # 2. Extract direct career job anchor links matching target keywords
                soup = BeautifulSoup(resp.text, "lxml")
                for a in soup.select("a[href]"):
                    href = (a.get("href") or "").strip()
                    title = a.get_text(" ", strip=True)
                    if not title or len(title) < 6 or len(title) > 140:
                        continue
                    if not self.matches_role_filter(title, enforce=filter_target_roles):
                        continue
                    abs_url = urljoin(str(resp.url), href)
                    if abs_url in seen_urls or abs_url.rstrip("/") == career_url.rstrip("/"):
                        continue
                    seen_urls.add(abs_url)
                    collected.append(
                        build_normalized_job_record(
                            job_id=f"career-{abs(hash(abs_url)) % 10**10}",
                            original_job_title=title,
                            company_name=emp["company_name"],
                            job_vacancy_url=abs_url,
                            original_job_portal=self.source_name,
                            company_industry=emp["industry"],
                            complete_job_description=f"Official career opening on {emp['company_name']}: {title}",
                            raw_location=emp["province"],
                            company_website=emp["website"],
                            official_company_career_page=career_url,
                            published_emails=page_emails,
                        )
                    )
            except Exception as exc:
                logger.debug("[CareerPages] Skipping %s: %s", career_url, exc)

        return ConnectorResult(
            source_id=self.source_id,
            source_name=self.source_name,
            status="success",
            pages_fetched=pages_fetched,
            jobs=collected,
        )


def load_local_vietnam_company_seeds() -> List[Dict[str, Any]]:
    """
    Import legitimate pre-collected Vietnamese employer records from workspace datasets
    (YellowPages VN and DoanhNghiep.vn) to enrich company domain/industry/MST matching.
    """
    seeds: List[Dict[str, Any]] = []
    for emp in CURATED_EMPLOYERS:
        seeds.append(
            {
                "company_name": emp["company_name"],
                "industry": emp["industry"],
                "province_city": emp["province"],
                "official_website": emp["website"],
                "official_domain": extract_clean_domain(emp["website"]),
                "official_career_page": emp["career_url"],
                "source_portal": "Curated Vietnam Employers",
            }
        )

    ws_root = Path(__file__).resolve().parents[4]
    yp_csv = ws_root / "yellowpages_vn_scraper" / "output" / "companies_by_category.csv"
    if yp_csv.exists():
        try:
            with yp_csv.open("r", encoding="utf-8-sig", newline="") as fh:
                reader = csv.DictReader(fh)
                for row in reader:
                    cname = (row.get("Company Name") or "").strip()
                    web = (row.get("Website") or "").strip()
                    if not cname:
                        continue
                    seeds.append(
                        {
                            "company_name": cname,
                            "industry": (row.get("Category") or "").strip() or None,
                            "address": (row.get("Address") or "").strip() or None,
                            "province_city": (row.get("Address") or "").strip() or None,
                            "official_website": web or None,
                            "official_domain": extract_clean_domain(web) if web else None,
                            "published_business_contact": (row.get("Phone Numbers") or "").strip() or None,
                            "source_portal": "YellowPages VN Seed",
                        }
                    )
        except Exception as exc:
            logger.debug("Could not load YellowPages seed: %s", exc)

    dn_csv = ws_root / "vietnam_company_database" / "exports" / "companies.csv"
    if dn_csv.exists():
        try:
            with dn_csv.open("r", encoding="utf-8-sig", newline="") as fh:
                reader = csv.DictReader(fh)
                for row in reader:
                    cname = (row.get("name_vi") or row.get("name_en") or "").strip()
                    if not cname:
                        continue
                    seeds.append(
                        {
                            "company_name": cname,
                            "tax_code_mst": (row.get("mst") or "").strip() or None,
                            "industry": (row.get("industry_name") or "").strip() or None,
                            "province_city": (row.get("province_name") or "").strip() or None,
                            "address": (row.get("address_full") or "").strip() or None,
                            "source_portal": "DoanhNghiep.vn Registry Seed",
                        }
                    )
        except Exception as exc:
            logger.debug("Could not load DoanhNghiep seed: %s", exc)

    return seeds
