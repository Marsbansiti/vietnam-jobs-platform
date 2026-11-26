"""Email extraction, strict corporate validation (zero guessing), MX verification, and website career-page crawler."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import urljoin, urlparse

import dns.resolver
from bs4 import BeautifulSoup

from vn_jobs.http_client import RateLimitedHttpClient

logger = logging.getLogger(__name__)

EMAIL_REGEX = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", re.IGNORECASE)
OBFUSCATED_REGEX = re.compile(
    r"([a-zA-Z0-9_.+-]+)\s*(?:\[at\]|\(at\)|\bat\b)\s*([a-zA-Z0-9-]+)\s*(?:\[dot\]|\(dot\)|\bdot\b)\s*([a-zA-Z]{2,10}(?:\.[a-zA-Z]{2,10})?)",
    re.IGNORECASE,
)

# Personal consumer freemail & placeholder domains never collected as corporate recruitment contacts
FREEMAIL_AND_INVALID_DOMAINS: Set[str] = {
    "gmail.com", "yahoo.com", "yahoo.com.vn", "yahoo.co.uk", "hotmail.com",
    "outlook.com", "live.com", "icloud.com", "mail.com", "protonmail.com",
    "proton.me", "zoho.com", "gmx.com", "ymail.com", "msn.com",
    "example.com", "domain.com", "company.com", "yourdomain.com", "email.com",
    "test.com", "sample.com", "sentry.io", "wixpress.com",
}

DIRECTORY_AND_PORTAL_DOMAINS: Set[str] = {
    "vietnamworks.com", "topcv.vn", "careerviet.vn", "vieclam24h.vn", "jobsgo.vn",
    "careerlink.vn", "timviec365.vn", "123job.vn", "mywork.com.vn", "joboko.com",
    "indeed.com", "glints.com", "cake.me", "linkedin.com", "jobstreet.vn",
    "itviec.com", "topdev.vn", "devwork.vn", "viblo.asia", "ybox.vn",
    "hoteljob.vn", "hrchannels.com", "navigossearch.com", "viecngay.vn",
    "timviecnhanh.com", "tuoitre.vn", "careerjet.vn", "jooble.org",
    "facebook.com", "youtube.com", "instagram.com", "twitter.com", "x.com",
    "tiktok.com", "wikipedia.org", "google.com", "yellowpages.com.vn",
}

BAD_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".pdf", ".css", ".js")


@dataclass
class DiscoveredEmail:
    email: str
    email_type: str  # hr | recruitment | careers | jobs | talent_acquisition | general | other_corporate
    source_url: Optional[str]
    is_domain_matched: bool
    mx_valid: bool
    verification_status: str


def extract_clean_domain(url: Optional[str]) -> Optional[str]:
    """Extract normalized root/host domain excluding job boards and social networks."""
    if not url:
        return None
    raw = url.strip()
    if not raw.startswith(("http://", "https://")):
        raw = f"https://{raw}"
    try:
        parsed = urlparse(raw)
        host = (parsed.netloc or "").lower().split(":")[0]
        if host.startswith("www."):
            host = host[4:]
        if not host or "." not in host:
            return None
        if any(host == d or host.endswith(f".{d}") for d in DIRECTORY_AND_PORTAL_DOMAINS):
            return None
        return host
    except Exception:
        return None


def is_valid_public_corporate_email(email: str) -> bool:
    """Validate syntax and filter out consumer freemail, placeholders, and asset filenames."""
    if not email or "@" not in email:
        return False
    cleaned = email.strip(".,;:()[]{}<>\"' ").lower()
    if any(cleaned.endswith(ext) for ext in BAD_EXTENSIONS):
        return False
    if not EMAIL_REGEX.fullmatch(cleaned):
        return False
    local, domain = cleaned.split("@", 1)
    if len(local) < 2 or len(domain) < 4 or "." not in domain:
        return False
    tld = domain.rsplit(".", 1)[-1]
    if not tld.isalpha() or len(tld) < 2 or len(tld) > 12:
        return False
    if domain in FREEMAIL_AND_INVALID_DOMAINS or domain.endswith((".png", ".jpg", ".svg")):
        return False
    if any(domain == d or domain.endswith(f".{d}") for d in DIRECTORY_AND_PORTAL_DOMAINS):
        return False
    return True


def extract_emails_from_text(text: Optional[str]) -> List[str]:
    """Extract deduplicated, valid public corporate emails from text or HTML."""
    if not text:
        return []
    deobfuscated = OBFUSCATED_REGEX.sub(r"\1@\2.\3", text)
    found: Set[str] = set()
    for match in EMAIL_REGEX.findall(deobfuscated):
        candidate = match.strip(".,;:()[]{}<>\"' ").lower()
        if is_valid_public_corporate_email(candidate):
            found.add(candidate)
    return sorted(found)


def classify_email_type(email: str) -> str:
    """Categorize corporate email by recruitment priority role."""
    local = email.split("@", 1)[0].lower()
    if any(k in local for k in ("talent", "ta@", "talentacquisition", "talent_acquisition")):
        return "talent_acquisition"
    if any(k in local for k in ("recruit", "recruitment", "tuyendung", "tuyen-dung", "hiring")):
        return "recruitment"
    if local.startswith("career") or "careers" in local:
        return "careers"
    if local == "jobs" or local.startswith("job"):
        return "jobs"
    if any(k in local for k in ("hr", "nhansu", "nhan-su", "humanresource", "people", "personnel")):
        return "hr"
    if any(k in local for k in ("info", "contact", "lienhe", "office", "hello", "admin", "support")):
        return "general"
    return "other_corporate"


def domain_matches_company(email: str, official_domain: Optional[str]) -> bool:
    if not official_domain or "@" not in email:
        return False
    email_domain = email.split("@", 1)[1].lower()
    official_clean = official_domain.lower().removeprefix("www.")
    return email_domain == official_clean or email_domain.endswith(f".{official_clean}") or official_clean.endswith(f".{email_domain}")


class EmailDiscoveryEngine:
    """Discovers and verifies publicly published recruitment emails (strictly zero guessing)."""

    def __init__(self, http_client: Optional[RateLimitedHttpClient] = None, enable_mx: bool = True) -> None:
        self.http = http_client
        self.enable_mx = enable_mx
        self._mx_cache: Dict[str, bool] = {}

    def check_mx(self, domain: str) -> bool:
        if not self.enable_mx or not domain or "." not in domain:
            return False
        dom = domain.lower().strip()
        if dom in self._mx_cache:
            return self._mx_cache[dom]
        try:
            records = dns.resolver.resolve(dom, "MX", lifetime=3.0)
            valid = len(records) > 0
        except Exception:
            valid = False
        self._mx_cache[dom] = valid
        return valid

    def evaluate_emails(
        self,
        raw_emails: List[str],
        source_url: Optional[str],
        official_domain: Optional[str],
    ) -> List[DiscoveredEmail]:
        """Validate, classify, check domain match and MX records for extracted emails."""
        results: List[DiscoveredEmail] = []
        seen: Set[str] = set()
        for raw in raw_emails:
            email = raw.strip().lower()
            if email in seen or not is_valid_public_corporate_email(email):
                continue
            seen.add(email)
            email_dom = email.split("@", 1)[1]
            dom_matched = domain_matches_company(email, official_domain)
            mx_ok = self.check_mx(email_dom)
            if dom_matched and mx_ok:
                status = "Verified (Domain + MX)"
            elif dom_matched:
                status = "Published (Domain Match)"
            elif mx_ok:
                status = "Published (MX Valid)"
            else:
                status = "Published (Unverified MX)"

            results.append(
                DiscoveredEmail(
                    email=email,
                    email_type=classify_email_type(email),
                    source_url=source_url,
                    is_domain_matched=dom_matched,
                    mx_valid=mx_ok,
                    verification_status=status,
                )
            )

        # Sort highest priority recruitment types + domain matched first
        priority = {
            "recruitment": 0,
            "careers": 1,
            "hr": 2,
            "jobs": 3,
            "talent_acquisition": 4,
            "general": 5,
            "other_corporate": 6,
        }
        results.sort(key=lambda d: (0 if d.is_domain_matched else 1, priority.get(d.email_type, 9), d.email))
        return results

    def crawl_company_public_pages(
        self,
        website_url: str,
        official_domain: Optional[str] = None,
        max_pages: int = 4,
    ) -> Tuple[Optional[str], List[DiscoveredEmail]]:
        """
        Inspect public homepage + career/contact pages of an employer website to find:
        - Official career page URL
        - Publicly published HR / careers / recruitment emails (never guessed)
        """
        if not self.http or not website_url:
            return None, []

        norm_site = website_url if website_url.startswith(("http://", "https://")) else f"https://{website_url}"
        domain = official_domain or extract_clean_domain(norm_site)
        if not domain:
            return None, []

        candidate_paths = ["/", "/careers", "/career", "/tuyen-dung", "/contact", "/lien-he"]
        discovered_emails: List[DiscoveredEmail] = []
        seen_emails: Set[str] = set()
        career_page_url: Optional[str] = None

        visited: Set[str] = set()
        pages_fetched = 0

        # First fetch homepage to spot explicit career/contact links
        try:
            resp = self.http.get(norm_site)
            if resp and resp.status_code == 200:
                visited.add(str(resp.url))
                pages_fetched += 1
                soup = BeautifulSoup(resp.text, "lxml")

                # Collect mailto: links + visible text emails
                mailto_emails = [
                    a.get("href", "").replace("mailto:", "").split("?")[0]
                    for a in soup.select("a[href^='mailto:']")
                ]
                page_emails = extract_emails_from_text(resp.text) + mailto_emails
                for item in self.evaluate_emails(page_emails, str(resp.url), domain):
                    if item.email not in seen_emails:
                        seen_emails.add(item.email)
                        discovered_emails.append(item)

                # Discover internal career / contact URLs
                extra_links: List[str] = []
                for a in soup.select("a[href]"):
                    href = (a.get("href") or "").strip()
                    txt = a.get_text(" ", strip=True).lower()
                    abs_url = urljoin(str(resp.url), href)
                    if extract_clean_domain(abs_url) != domain:
                        continue
                    if any(k in href.lower() or k in txt for k in ("tuyen-dung", "tuyển dụng", "career", "jobs", "viec-lam")):
                        if not career_page_url:
                            career_page_url = abs_url
                        extra_links.append(abs_url)
                    elif any(k in href.lower() or k in txt for k in ("contact", "lien-he", "liên hệ")):
                        extra_links.append(abs_url)

                for link in extra_links:
                    if pages_fetched >= max_pages:
                        break
                    if link in visited:
                        continue
                    visited.add(link)
                    sub = self.http.get(link)
                    if sub and sub.status_code == 200:
                        pages_fetched += 1
                        sub_soup = BeautifulSoup(sub.text, "lxml")
                        sub_mailtos = [
                            a.get("href", "").replace("mailto:", "").split("?")[0]
                            for a in sub_soup.select("a[href^='mailto:']")
                        ]
                        sub_emails = extract_emails_from_text(sub.text) + sub_mailtos
                        for item in self.evaluate_emails(sub_emails, str(sub.url), domain):
                            if item.email not in seen_emails:
                                seen_emails.add(item.email)
                                discovered_emails.append(item)
        except Exception as exc:
            logger.debug("Career page crawl skipped for %s: %s", norm_site, exc)

        # Probe standard paths if budget remains and no career page found yet
        if pages_fetched < max_pages and not discovered_emails:
            for suffix in candidate_paths[1:]:
                if pages_fetched >= max_pages:
                    break
                probe_url = urljoin(norm_site.rstrip("/") + "/", suffix.lstrip("/"))
                if probe_url in visited:
                    continue
                visited.add(probe_url)
                try:
                    sub = self.http.get(probe_url)
                    if sub and sub.status_code == 200:
                        pages_fetched += 1
                        if any(k in suffix for k in ("career", "tuyen-dung")) and not career_page_url:
                            career_page_url = str(sub.url)
                        for item in self.evaluate_emails(extract_emails_from_text(sub.text), str(sub.url), domain):
                            if item.email not in seen_emails:
                                seen_emails.add(item.email)
                                discovered_emails.append(item)
                except Exception:
                    continue

        return career_page_url, discovered_emails


def map_discovered_emails_to_columns(emails: List[DiscoveredEmail]) -> Dict[str, Optional[str]]:
    """Map ranked DiscoveredEmail objects into explicit role columns (leaving missing ones NULL)."""
    cols: Dict[str, Optional[str]] = {
        "hr_email": None,
        "recruitment_email": None,
        "careers_email": None,
        "jobs_email": None,
        "talent_acquisition_email": None,
        "general_company_email": None,
        "email_source_url": None,
        "email_type": None,
        "verification_status": "No Public Email Found",
    }
    if not emails:
        return cols

    for item in emails:
        if item.email_type == "hr" and not cols["hr_email"]:
            cols["hr_email"] = item.email
        elif item.email_type == "recruitment" and not cols["recruitment_email"]:
            cols["recruitment_email"] = item.email
        elif item.email_type == "careers" and not cols["careers_email"]:
            cols["careers_email"] = item.email
        elif item.email_type == "jobs" and not cols["jobs_email"]:
            cols["jobs_email"] = item.email
        elif item.email_type == "talent_acquisition" and not cols["talent_acquisition_email"]:
            cols["talent_acquisition_email"] = item.email
        elif item.email_type == "general" and not cols["general_company_email"]:
            cols["general_company_email"] = item.email
        elif item.email_type == "other_corporate" and not cols["general_company_email"]:
            cols["general_company_email"] = item.email

    top = emails[0]
    cols["email_source_url"] = top.source_url
    cols["email_type"] = top.email_type
    cols["verification_status"] = top.verification_status
    return cols
