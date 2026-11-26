"""Application settings, target job positions, and portal catalog configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class SourceConfig:
    source_id: str
    name: str
    base_url: str
    portal_type: str  # portal | aggregator | company_careers | directory
    access_method: str  # public_json_api | next_data | html_ld_json | jobspy_feed | partner_api | curated_careers
    rate_limit_rpm: int
    enabled_by_default: bool
    notes: str


# All 28 requested portals + Company Career Pages & Aggregators
PORTAL_CATALOG: Tuple[SourceConfig, ...] = (
    SourceConfig("vietnamworks", "VietnamWorks", "https://www.vietnamworks.com", "portal", "public_json_api", 60, True, "Uses public ms.vietnamworks.com job-search API"),
    SourceConfig("topdev", "TopDev", "https://topdev.vn", "portal", "public_json_api", 60, True, "Uses public api.topdev.vn/td/v2/jobs API"),
    SourceConfig("glints", "Glints", "https://glints.com/vn", "portal", "next_data", 40, True, "Parses __NEXT_DATA__ public search JSON"),
    SourceConfig("vieclam24h", "Vieclam24h", "https://vieclam24h.vn", "portal", "next_data", 30, True, "Parses public Next.js SSR job listings"),
    SourceConfig("careerviet", "CareerViet", "https://careerviet.vn", "portal", "html_ld_json", 30, True, "Parses public HTML and JSON-LD job listings"),
    SourceConfig("careerlink", "CareerLink", "https://www.careerlink.vn", "portal", "html_ld_json", 30, True, "Parses public HTML job cards & job pages"),
    SourceConfig("123job", "123Job", "https://123job.vn", "portal", "html_ld_json", 30, True, "Parses public HTML job listings"),
    SourceConfig("hoteljob", "Hoteljob", "https://www.hoteljob.vn", "portal", "html_ld_json", 30, True, "Parses public HTML & Schema.org JobPosting JSON-LD"),
    SourceConfig("viecngay", "ViecNgay", "https://www.viecngay.vn", "portal", "html_ld_json", 30, True, "Parses public HTML & JSON-LD job listings"),
    SourceConfig("ybox", "Ybox", "https://ybox.vn", "portal", "html_ld_json", 20, True, "Parses public recruitment posts"),
    SourceConfig("topcv", "TopCV", "https://www.topcv.vn", "portal", "partner_api", 20, True, "Public sitemap/partner API or curl_cffi permitted public listings"),
    SourceConfig("itviec", "ITviec", "https://itviec.com", "portal", "partner_api", 20, True, "Permitted public listings / partner feed (respects Cloudflare)"),
    SourceConfig("jobsgo", "JobsGO", "https://jobsgo.vn", "portal", "partner_api", 20, True, "Partner/API feed or permitted public access"),
    SourceConfig("timviec365", "Timviec365", "https://timviec365.vn", "portal", "partner_api", 20, True, "Partner/API feed (403 on raw bot user-agents)"),
    SourceConfig("mywork", "MyWork", "https://mywork.com.vn", "portal", "partner_api", 20, True, "Partner/API feed (403 on raw bot user-agents)"),
    SourceConfig("joboko", "Joboko", "https://vn.joboko.com", "portal", "html_ld_json", 20, True, "Public search listings where accessible"),
    SourceConfig("indeed_vn", "Indeed Vietnam", "https://vn.indeed.com", "aggregator", "jobspy_feed", 20, True, "Authorized feed / python-jobspy Vietnam query"),
    SourceConfig("cake", "Cake", "https://www.cake.me", "portal", "html_ld_json", 20, True, "Public Vietnam job listings"),
    SourceConfig("linkedin_jobs", "LinkedIn Jobs", "https://www.linkedin.com/jobs", "portal", "jobspy_feed", 15, True, "Public unauthenticated LinkedIn guest job pages only (no login bypass)"),
    SourceConfig("jobstreet", "JobStreet", "https://www.jobstreet.vn", "portal", "partner_api", 20, True, "Partner feed / regional redirect check"),
    SourceConfig("devwork", "Devwork", "https://devwork.vn", "portal", "html_ld_json", 20, True, "Public recruitment feed when reachable"),
    SourceConfig("viblo_jobs", "Viblo Jobs", "https://jobs.viblo.asia", "portal", "public_json_api", 20, True, "Public JSON/HTML when DNS reachable"),
    SourceConfig("hrchannels", "HRchannels", "https://www.hrchannels.com", "portal", "html_ld_json", 20, True, "Executive recruitment public listings"),
    SourceConfig("navigos_search", "Navigos Search", "https://www.navigossearch.com", "portal", "html_ld_json", 20, True, "Navigos executive jobs public feed"),
    SourceConfig("timviecnhanh", "Timviecnhanh", "https://timviecnhanh.com", "portal", "partner_api", 20, True, "Partner feed (403 on raw bots)"),
    SourceConfig("tuoitre_vieclam", "Tuổi Trẻ Việc Làm", "https://vieclam.tuoitre.vn", "portal", "html_ld_json", 20, True, "Public regional listings"),
    SourceConfig("careerjet", "CareerJet", "https://www.careerjet.vn", "aggregator", "html_ld_json", 20, True, "Public CareerJet Vietnam search"),
    SourceConfig("jooble", "Jooble", "https://vn.jooble.org", "aggregator", "partner_api", 20, True, "Official Jooble REST API (requires JOOBLE_API_KEY)"),
    SourceConfig("company_career_pages", "Official Company Career Pages", "https://careers.local", "company_careers", "curated_careers", 30, True, "Direct employer websites & Schema.org JobPosting / ATS APIs"),
)


TARGET_JOB_CATEGORIES: Dict[str, List[str]] = {
    "Excel and Data Entry": [
        "Data Entry Operator",
        "Data Entry Executive",
        "Excel Operator",
        "MIS Assistant",
        "Back Office Executive",
        "Computer Operator",
        "Office Assistant",
        "Data Processing Executive",
        "Documentation Executive",
        "Reporting Assistant",
    ],
    "Accounts and Finance": [
        "Accounts Assistant",
        "Accounts Executive",
        "Junior Accountant",
        "Account Associate",
        "Finance Executive",
        "Billing Executive",
        "Accounts Receivable Executive",
        "Accounts Payable Executive",
        "Financial Data Entry Operator",
        "Finance & MIS Executive",
    ],
    "MIS and Reporting": [
        "MIS Executive",
        "MIS Analyst",
        "MIS Coordinator",
        "Reporting Analyst",
        "Data Reporting Executive",
        "Business Reporting Executive",
        "MIS Specialist",
        "Operations Analyst",
        "Business Operations Executive",
        "Dashboard Reporting Executive",
    ],
    "Advanced Excel and Analytics": [
        "Advanced Excel Specialist",
        "Excel Analyst",
        "Data Analyst",
        "Business Analyst",
        "Financial Analyst",
        "Operations Data Analyst",
        "Reporting Specialist",
        "Data Visualization Analyst",
        "Power BI Analyst",
        "Workforce Management Analyst",
    ],
}

# Bilingual search queries (English + Vietnamese) for broad portal coverage
SEARCH_QUERIES_BILINGUAL: List[Tuple[str, str]] = [
    ("Data Entry Operator", "Nhân viên nhập liệu"),
    ("Excel Operator", "Nhân viên Excel"),
    ("Back Office Executive", "Nhân viên văn phòng"),
    ("Office Assistant", "Trợ lý văn phòng"),
    ("Documentation Executive", "Nhân viên chứng từ"),
    ("Accounts Executive", "Chuyên viên kế toán"),
    ("Accounts Assistant", "Nhân viên kế toán"),
    ("Junior Accountant", "Kế toán viên"),
    ("Finance Executive", "Chuyên viên tài chính"),
    ("Billing Executive", "Kế toán thanh toán"),
    ("Accounts Receivable Executive", "Kế toán công nợ"),
    ("MIS Executive", "Nhân viên MIS"),
    ("MIS Analyst", "Chuyên viên phân tích MIS"),
    ("Reporting Analyst", "Chuyên viên báo cáo"),
    ("Operations Analyst", "Chuyên viên phân tích vận hành"),
    ("Data Analyst", "Chuyên viên phân tích dữ liệu"),
    ("Business Analyst", "Chuyên viên phân tích nghiệp vụ"),
    ("Financial Analyst", "Chuyên viên phân tích tài chính"),
    ("Power BI Analyst", "Chuyên viên Power BI"),
    ("Workforce Management Analyst", "Chuyên viên WFM"),
]


class Settings:
    def __init__(self) -> None:
        self.database_url: str = os.getenv(
            "DATABASE_URL",
            "postgresql+psycopg://vnjobs:vnjobs_password@localhost:5432/vietnam_jobs",
        )
        self.sqlite_fallback_path: Path = BASE_DIR / os.getenv(
            "SQLITE_FALLBACK_PATH", "data/vietnam_jobs.sqlite3"
        )
        self.allow_sqlite_fallback: bool = os.getenv("ALLOW_SQLITE_FALLBACK", "true").lower() == "true"
        self.target_job_count: int = int(os.getenv("TARGET_JOB_COUNT", "20000"))
        self.request_timeout: float = float(os.getenv("REQUEST_TIMEOUT_SECONDS", "15"))
        self.rate_limit_delay: float = float(os.getenv("RATE_LIMIT_DELAY_SECONDS", "0.35"))
        self.max_retries: int = int(os.getenv("MAX_RETRIES", "3"))
        self.respect_robots_txt: bool = os.getenv("RESPECT_ROBOTS_TXT", "true").lower() == "true"
        self.user_agent: str = os.getenv(
            "USER_AGENT",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        )
        self.data_dir: Path = BASE_DIR / os.getenv("DATA_DIR", "data")
        self.export_dir: Path = BASE_DIR / os.getenv("EXPORT_DIR", "exports")
        self.log_dir: Path = BASE_DIR / os.getenv("LOG_DIR", "logs")
        self.rapidapi_jsearch_key: str = os.getenv("RAPIDAPI_JSEARCH_KEY", "")
        self.serpapi_key: str = os.getenv("SERPAPI_KEY", "")
        self.jooble_api_key: str = os.getenv("JOOBLE_API_KEY", "")
        self.enable_website_email_discovery: bool = os.getenv("ENABLE_WEBSITE_EMAIL_DISCOVERY", "true").lower() == "true"
        self.enable_linkedin_research: bool = os.getenv("ENABLE_LINKEDIN_COMPANY_RESEARCH", "true").lower() == "true"
        self.enable_mx_verification: bool = os.getenv("ENABLE_MX_VERIFICATION", "true").lower() == "true"
        self.max_companies_to_enrich: int = int(os.getenv("MAX_COMPANIES_TO_ENRICH_PER_RUN", "500"))

        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.export_dir.mkdir(parents=True, exist_ok=True)
        self.log_dir.mkdir(parents=True, exist_ok=True)
