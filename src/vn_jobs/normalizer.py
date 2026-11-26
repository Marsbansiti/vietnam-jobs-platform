"""Normalization utilities for Vietnamese salaries, dates, experience, and completeness scoring."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Tuple


# Vietnamese salary patterns: "10 - 15 triệu", "Từ 12 triệu", "Trên 20tr", "$800 - $1200", "1,000 - 1,500 USD"
TRIEU_RANGE_RE = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*(?:-|–|đến|to)\s*(\d+(?:[.,]\d+)?)\s*(?:triệu|tr\b|trieu|m\b)",
    re.IGNORECASE,
)
TRIEU_SINGLE_RE = re.compile(
    r"(?:từ|trên|tới|up to|from|lương)?\s*(\d+(?:[.,]\d+)?)\s*(?:triệu|tr\b|trieu)",
    re.IGNORECASE,
)
USD_RANGE_RE = re.compile(
    r"(?:\$|usd)?\s*(\d[\d,]*)\s*(?:-|–|đến|to)\s*(?:\$|usd)?\s*(\d[\d,]*)\s*(?:usd|\$)",
    re.IGNORECASE,
)
USD_SINGLE_RE = re.compile(
    r"(?:\$|usd)\s*(\d[\d,]*)|(\d[\d,]*)\s*(?:usd|\$)",
    re.IGNORECASE,
)


def _to_float(num_str: str) -> float:
    cleaned = num_str.strip().replace(",", "")
    if cleaned.count(".") == 1 and len(cleaned.split(".")[1]) == 3 and len(cleaned.split(".")[0]) >= 1:
        # Likely thousand separator in Vietnamese notation e.g. 15.000.000
        return float(cleaned.replace(".", ""))
    return float(cleaned.replace(",", "."))


def _safe_float(val: Any) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    txt = str(val).strip().replace(",", "")
    if not txt:
        return None
    try:
        return float(txt)
    except ValueError:
        return None


def normalize_salary(
    salary_min: Optional[float] = None,
    salary_max: Optional[float] = None,
    currency: Optional[str] = None,
    salary_raw: Optional[str] = None,
) -> Dict[str, Any]:
    """Normalize Vietnam salary values (VND / Triệu VNĐ / USD / Thương lượng)."""
    smin_num = _safe_float(salary_min)
    smax_num = _safe_float(salary_max)
    if smin_num is not None and smin_num > 0:
        cur = (currency or ("USD" if smin_num < 20000 else "VND")).upper()
        smax = smax_num if smax_num is not None and smax_num >= smin_num else smin_num
        return {
            "salary_min": smin_num,
            "salary_max": smax,
            "currency": cur,
            "salary_raw": salary_raw or f"{int(smin_num):,} - {int(smax):,} {cur}",
        }

    raw = (salary_raw or "").strip()
    if not raw or any(w in raw.lower() for w in ("thương lượng", "thỏa thuận", "negotiable", "cạnh tranh", "competitive")):
        return {
            "salary_min": None,
            "salary_max": None,
            "currency": None,
            "salary_raw": raw or "Thương lượng",
        }

    m = TRIEU_RANGE_RE.search(raw)
    if m:
        v1 = float(m.group(1).replace(",", ".")) * 1_000_000
        v2 = float(m.group(2).replace(",", ".")) * 1_000_000
        return {
            "salary_min": min(v1, v2),
            "salary_max": max(v1, v2),
            "currency": "VND",
            "salary_raw": raw,
        }

    m = TRIEU_SINGLE_RE.search(raw)
    if m:
        val = float(m.group(1).replace(",", ".")) * 1_000_000
        return {"salary_min": val, "salary_max": val, "currency": "VND", "salary_raw": raw}

    m = USD_RANGE_RE.search(raw)
    if m:
        v1 = _to_float(m.group(1))
        v2 = _to_float(m.group(2))
        return {"salary_min": min(v1, v2), "salary_max": max(v1, v2), "currency": "USD", "salary_raw": raw}

    m = USD_SINGLE_RE.search(raw)
    if m:
        token = m.group(1) or m.group(2)
        val = _to_float(token)
        return {"salary_min": val, "salary_max": val, "currency": "USD", "salary_raw": raw}

    return {"salary_min": None, "salary_max": None, "currency": None, "salary_raw": raw}


def normalize_date(raw_date: Optional[str]) -> Optional[str]:
    """Normalize ISO, DD/MM/YYYY, DD-MM-YYYY, or Vietnamese relative dates to YYYY-MM-DD."""
    if not raw_date:
        return None
    s = str(raw_date).strip()
    if not s or s.lower() in ("none", "null", "nan"):
        return None

    # ISO prefix YYYY-MM-DD
    iso_m = re.match(r"^(\d{4}-\d{2}-\d{2})", s)
    if iso_m:
        return iso_m.group(1)

    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(s[:10], fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue

    low = s.lower()
    now = datetime.now(timezone.utc)
    if any(k in low for k in ("hôm nay", "today", "mới đăng", "just now")):
        return now.strftime("%Y-%m-%d")
    if any(k in low for k in ("hôm qua", "yesterday")):
        return (now - timedelta(days=1)).strftime("%Y-%m-%d")

    days_m = re.search(r"(\d+)\s*(?:ngày|days?|d)\s*(?:trước|ago)?", low)
    if days_m:
        delta = int(days_m.group(1))
        return (now - timedelta(days=delta)).strftime("%Y-%m-%d")

    rem_m = re.search(r"còn\s*(\d+)\s*ngày", low)
    if rem_m:
        delta = int(rem_m.group(1))
        return (now + timedelta(days=delta)).strftime("%Y-%m-%d")

    return None


def is_deadline_expired(deadline_str: Optional[str], reference_date: Optional[str] = None) -> bool:
    """Check if normalized YYYY-MM-DD deadline is strictly before reference date (or today)."""
    norm = normalize_date(deadline_str)
    if not norm:
        return False
    ref = reference_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return norm < ref


def extract_experience_text(text: Optional[str]) -> Optional[str]:
    """Extract standardized experience requirement from description or raw attribute."""
    if not text:
        return None
    low = text.lower()
    if any(k in low for k in ("không yêu cầu kinh nghiệm", "no experience", "fresher", "chưa có kinh nghiệm")):
        return "0 years / Fresher"
    m = re.search(r"(\d+(?:\s*-\s*\d+)?\s*(?:năm|years?|yrs?))", text, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    return text.strip()[:120] if len(text.strip()) <= 80 else None


def compute_completeness_score(record: Dict[str, Any]) -> int:
    """Score record completeness (0-100) to keep highest-quality record during cross-portal deduplication."""
    score = 0
    weights = (
        ("complete_job_description", 20),
        ("job_requirements", 10),
        ("salary_min", 10),
        ("province_city", 10),
        ("company_website", 10),
        ("official_company_career_page", 10),
        ("public_hr_email", 10),
        ("public_recruitment_email", 10),
        ("public_careers_email", 5),
        ("application_deadline", 5),
    )
    for key, weight in weights:
        val = record.get(key)
        if val is not None and str(val).strip() != "":
            score += weight
    return score
