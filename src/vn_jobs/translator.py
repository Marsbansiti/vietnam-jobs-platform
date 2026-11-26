"""Vietnamese <-> English job title translation, normalization, and 4-domain categorization."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from rapidfuzz import fuzz

from vn_jobs.config import TARGET_JOB_CATEGORIES
from vn_jobs.provinces import strip_vietnamese_accents


@dataclass(frozen=True)
class TitleMapping:
    english_title: str
    vietnamese_title: str
    category: str
    keywords: Tuple[str, ...]
    aliases: Tuple[str, ...]


# Accurate Vietnamese & English recruitment terminology covering all 40 core target roles + common VN equivalents
TITLE_DICTIONARY: Tuple[TitleMapping, ...] = (
    # 1. Excel and Data Entry
    TitleMapping("Data Entry Operator", "Nhân viên nhập liệu", "Excel and Data Entry", ("nhập liệu", "data entry", "excel", "đánh máy"), ("data entry operator", "nhan vien nhap lieu", "nhap lieu")),
    TitleMapping("Data Entry Executive", "Chuyên viên nhập liệu", "Excel and Data Entry", ("nhập liệu", "data entry", "excel", "dữ liệu"), ("data entry executive", "chuyen vien nhap lieu", "nhan vien nhap du lieu")),
    TitleMapping("Excel Operator", "Nhân viên xử lý dữ liệu Excel", "Excel and Data Entry", ("excel", "xử lý dữ liệu", "bảng tính", "vlookup"), ("excel operator", "nhan vien xu ly du lieu excel", "nhan vien excel")),
    TitleMapping("MIS Assistant", "Trợ lý MIS", "Excel and Data Entry", ("mis", "trợ lý", "báo cáo", "excel"), ("mis assistant", "tro ly mis")),
    TitleMapping("Back Office Executive", "Nhân viên Back Office", "Excel and Data Entry", ("back office", "hành chính", "vận hành", "excel"), ("back office executive", "nhan vien back office", "back office", "hanh chinh back office")),
    TitleMapping("Computer Operator", "Nhân viên vận hành máy tính", "Excel and Data Entry", ("vận hành máy tính", "tin học văn phòng", "excel", "nhập liệu"), ("computer operator", "nhan vien van hanh may tinh", "nhan vien vi tinh")),
    TitleMapping("Office Assistant", "Trợ lý văn phòng", "Excel and Data Entry", ("trợ lý văn phòng", "hành chính văn phòng", "admin", "excel"), ("office assistant", "tro ly van phong", "nhan vien hanh chinh van phong", "admin assistant")),
    TitleMapping("Data Processing Executive", "Chuyên viên xử lý dữ liệu", "Excel and Data Entry", ("xử lý dữ liệu", "data processing", "excel", "kiểm tra dữ liệu"), ("data processing executive", "chuyen vien xu ly du lieu", "nhan vien xu ly du lieu")),
    TitleMapping("Documentation Executive", "Nhân viên chứng từ", "Excel and Data Entry", ("chứng từ", "hồ sơ", "xuất nhập khẩu", "excel"), ("documentation executive", "nhan vien chung tu", "chuyen vien chung tu", "nhan vien ho so")),
    TitleMapping("Reporting Assistant", "Trợ lý báo cáo", "Excel and Data Entry", ("báo cáo", "trợ lý", "excel", "tổng hợp số liệu"), ("reporting assistant", "tro ly bao cao", "nhan vien tong hop bao cao")),

    # 2. Accounts and Finance
    TitleMapping("Accounts Assistant", "Nhân viên kế toán", "Accounts and Finance", ("kế toán", "sổ sách", "hóa đơn", "excel"), ("accounts assistant", "nhan vien ke toan", "tro ly ke toan", "ke toan vien")),
    TitleMapping("Accounts Executive", "Chuyên viên kế toán", "Accounts and Finance", ("kế toán", "báo cáo tài chính", "thuế", "misa"), ("accounts executive", "chuyen vien ke toan", "ke toan tong hop", "general accountant")),
    TitleMapping("Junior Accountant", "Kế toán viên sơ cấp", "Accounts and Finance", ("kế toán viên", "hạch toán", "chứng từ", "excel"), ("junior accountant", "ke toan vien so cap", "ke toan noi bo")),
    TitleMapping("Account Associate", "Cộng tác viên kế toán", "Accounts and Finance", ("kế toán", "công nợ", "đối soát", "excel"), ("account associate", "cong tac vien ke toan", "nhan vien doi soat")),
    TitleMapping("Finance Executive", "Chuyên viên tài chính", "Accounts and Finance", ("tài chính", "ngân sách", "dòng tiền", "excel"), ("finance executive", "chuyen vien tai chinh", "nhan vien tai chinh")),
    TitleMapping("Billing Executive", "Chuyên viên thanh toán và xuất hóa đơn", "Accounts and Finance", ("hóa đơn", "thanh toán", "billing", "kế toán"), ("billing executive", "chuyen vien thanh toan", "ke toan thanh toan", "nhan vien xuat hoa don")),
    TitleMapping("Accounts Receivable Executive", "Kế toán công nợ phải thu", "Accounts and Finance", ("công nợ phải thu", "ar", "đối soát", "thu hồi công nợ"), ("accounts receivable executive", "accounts receivable", "ke toan cong no phai thu", "ke toan cong no")),
    TitleMapping("Accounts Payable Executive", "Kế toán công nợ phải trả", "Accounts and Finance", ("công nợ phải trả", "ap", "thanh toán nhà cung cấp", "hóa đơn"), ("accounts payable executive", "accounts payable", "ke toan cong no phai tra")),
    TitleMapping("Financial Data Entry Operator", "Nhân viên nhập liệu tài chính", "Accounts and Finance", ("nhập liệu tài chính", "chứng từ kế toán", "excel"), ("financial data entry operator", "nhan vien nhap lieu tai chinh")),
    TitleMapping("Finance & MIS Executive", "Chuyên viên Tài chính & MIS", "Accounts and Finance", ("tài chính", "mis", "báo cáo quản trị", "excel"), ("finance & mis executive", "finance and mis executive", "chuyen vien tai chinh mis", "ke toan quan tri")),

    # 3. MIS and Reporting
    TitleMapping("MIS Executive", "Nhân viên MIS", "MIS and Reporting", ("mis", "hệ thống thông tin quản lý", "báo cáo", "excel"), ("mis executive", "nhan vien mis", "chuyen vien mis")),
    TitleMapping("MIS Analyst", "Chuyên viên phân tích MIS", "MIS and Reporting", ("mis", "phân tích số liệu", "báo cáo", "sql", "excel"), ("mis analyst", "chuyen vien phan tich mis")),
    TitleMapping("MIS Coordinator", "Điều phối viên MIS", "MIS and Reporting", ("mis", "điều phối", "báo cáo vận hành", "excel"), ("mis coordinator", "dieu phoi vien mis")),
    TitleMapping("Reporting Analyst", "Chuyên viên phân tích báo cáo", "MIS and Reporting", ("báo cáo", "phân tích", "kpi", "excel", "sql"), ("reporting analyst", "chuyen vien phan tich bao cao", "chuyen vien bao cao")),
    TitleMapping("Data Reporting Executive", "Chuyên viên báo cáo dữ liệu", "MIS and Reporting", ("báo cáo dữ liệu", "data reporting", "excel", "bi"), ("data reporting executive", "chuyen vien bao cao du lieu")),
    TitleMapping("Business Reporting Executive", "Chuyên viên báo cáo kinh doanh", "MIS and Reporting", ("báo cáo kinh doanh", "sales report", "excel", "kpi"), ("business reporting executive", "chuyen vien bao cao kinh doanh", "nhan vien bao cao kinh doanh")),
    TitleMapping("MIS Specialist", "Chuyên gia MIS", "MIS and Reporting", ("mis", "quản trị dữ liệu", "dashboard", "vba"), ("mis specialist", "chuyen gia mis")),
    TitleMapping("Operations Analyst", "Chuyên viên phân tích vận hành", "MIS and Reporting", ("vận hành", "operations", "phân tích quy trình", "excel"), ("operations analyst", "chuyen vien phan tich van hanh")),
    TitleMapping("Business Operations Executive", "Chuyên viên vận hành kinh doanh", "MIS and Reporting", ("vận hành kinh doanh", "business operations", "báo cáo", "excel"), ("business operations executive", "chuyen vien van hanh kinh doanh", "nhan vien van hanh")),
    TitleMapping("Dashboard Reporting Executive", "Chuyên viên báo cáo Dashboard", "MIS and Reporting", ("dashboard", "báo cáo trực quan", "power bi", "excel"), ("dashboard reporting executive", "chuyen vien bao cao dashboard")),

    # 4. Advanced Excel and Analytics
    TitleMapping("Advanced Excel Specialist", "Chuyên viên Excel nâng cao", "Advanced Excel and Analytics", ("excel nâng cao", "vba", "macro", "power query", "pivot table"), ("advanced excel specialist", "chuyen vien excel nang cao", "excel vba")),
    TitleMapping("Excel Analyst", "Chuyên viên phân tích Excel", "Advanced Excel and Analytics", ("phân tích excel", "mô hình tài chính", "power query", "báo cáo"), ("excel analyst", "chuyen vien phan tich excel")),
    TitleMapping("Data Analyst", "Chuyên viên phân tích dữ liệu", "Advanced Excel and Analytics", ("phân tích dữ liệu", "data analyst", "sql", "python", "power bi", "excel"), ("data analyst", "chuyen vien phan tich du lieu", "nhan vien phan tich du lieu")),
    TitleMapping("Business Analyst", "Chuyên viên phân tích nghiệp vụ", "Advanced Excel and Analytics", ("phân tích nghiệp vụ", "business analyst", "ba", "quy trình", "brd"), ("business analyst", "chuyen vien phan tich nghiep vu", "phan tich nghiep vu")),
    TitleMapping("Financial Analyst", "Chuyên viên phân tích tài chính", "Advanced Excel and Analytics", ("phân tích tài chính", "financial analyst", "dự báo", "mô hình tài chính"), ("financial analyst", "chuyen vien phan tich tai chinh", "phan tich tai chinh")),
    TitleMapping("Operations Data Analyst", "Chuyên viên phân tích dữ liệu vận hành", "Advanced Excel and Analytics", ("dữ liệu vận hành", "logistics", "supply chain", "sql", "excel"), ("operations data analyst", "chuyen vien phan tich du lieu van hanh")),
    TitleMapping("Reporting Specialist", "Chuyên viên lập báo cáo chuyên sâu", "Advanced Excel and Analytics", ("báo cáo chuyên sâu", "bi", "excel", "kpi"), ("reporting specialist", "chuyen vien lap bao cao chuyen sau")),
    TitleMapping("Data Visualization Analyst", "Chuyên viên trực quan hóa dữ liệu", "Advanced Excel and Analytics", ("trực quan hóa dữ liệu", "tableau", "power bi", "looker"), ("data visualization analyst", "chuyen vien truc quan hoa du lieu")),
    TitleMapping("Power BI Analyst", "Chuyên viên phân tích Power BI", "Advanced Excel and Analytics", ("power bi", "dax", "power query", "dashboard", "bi"), ("power bi analyst", "chuyen vien phan tich power bi", "power bi developer")),
    TitleMapping("Workforce Management Analyst", "Chuyên viên quản trị nguồn lực (WFM)", "Advanced Excel and Analytics", ("wfm", "workforce management", "dự báo nhân sự", "excel"), ("workforce management analyst", "wfm analyst", "chuyen vien wfm")),
)

# Common Vietnamese -> English token dictionary for unknown/compound job titles
_VI_EN_TOKENS: Tuple[Tuple[str, str], ...] = (
    ("kế toán trưởng", "Chief Accountant"),
    ("kế toán tổng hợp", "General Accountant"),
    ("kế toán thuế", "Tax Accountant"),
    ("kế toán công nợ", "Accounts Receivable / Payable Executive"),
    ("kế toán thanh toán", "Billing / Accounts Payable Executive"),
    ("kế toán kho", "Inventory Accountant"),
    ("kế toán nội bộ", "Internal Accountant"),
    ("kế toán bán hàng", "Sales Accountant"),
    ("kế toán viên", "Accountant"),
    ("nhân viên kế toán", "Accounts Assistant"),
    ("chuyên viên kế toán", "Accounts Executive"),
    ("kiểm toán", "Audit Executive"),
    ("nhân viên nhập liệu", "Data Entry Operator"),
    ("chuyên viên nhập liệu", "Data Entry Executive"),
    ("nhân viên chứng từ", "Documentation Executive"),
    ("nhân viên hành chính", "Admin / Office Assistant"),
    ("trợ lý văn phòng", "Office Assistant"),
    ("hành chính nhân sự", "HR & Admin Executive"),
    ("hành chính văn phòng", "Office Administration Executive"),
    ("phân tích dữ liệu", "Data Analyst"),
    ("phân tích nghiệp vụ", "Business Analyst"),
    ("phân tích tài chính", "Financial Analyst"),
    ("phân tích kinh doanh", "Business Intelligence / Analyst"),
    ("báo cáo quản trị", "MIS / Management Reporting Executive"),
    ("xử lý dữ liệu", "Data Processing Executive"),
    ("vận hành", "Operations Executive"),
    ("tài chính", "Finance Executive"),
)

_EN_VI_TOKENS: Tuple[Tuple[str, str], ...] = (
    ("senior", "Cao cấp"),
    ("junior", "Sơ cấp"),
    ("lead", "Trưởng nhóm"),
    ("manager", "Quản lý"),
    ("specialist", "Chuyên viên"),
    ("executive", "Chuyên viên"),
    ("assistant", "Trợ lý"),
    ("coordinator", "Điều phối viên"),
    ("analyst", "Chuyên viên phân tích"),
    ("operator", "Nhân viên vận hành"),
    ("accountant", "Kế toán"),
    ("accounting", "Kế toán"),
    ("finance", "Tài chính"),
    ("financial", "Tài chính"),
    ("data entry", "Nhập liệu"),
    ("back office", "Hậu cần văn phòng"),
    ("reporting", "Báo cáo"),
    ("data", "Dữ liệu"),
    ("operations", "Vận hành"),
    ("intern", "Thực tập sinh"),
)


def _has_vietnamese_diacritics(text: str) -> bool:
    return bool(re.search(r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]", text.lower()))


def _clean_title_for_match(title: str) -> str:
    cleaned = re.sub(r"\(.*?\)|\[.*?\]", " ", title.lower())
    cleaned = re.sub(r"[-_/|,]+", " ", cleaned)
    return " ".join(cleaned.split())


def is_relevant_target_role(title: str, description: str = "") -> bool:
    """Determine if a vacancy belongs to Excel, Data Entry, Accounting, Finance, MIS, Reporting, or Analytics."""
    haystack = f"{title} {description[:600]}".lower()
    target_terms = (
        "excel", "data entry", "nhập liệu", "nhap lieu", "reporting", "báo cáo", "bao cao",
        "account", "kế toán", "ke toan", "finance", "tài chính", "tai chinh", "billing", "công nợ",
        "back office", "documentation", "chứng từ", "chung tu", "office assistant", "trợ lý văn phòng",
        "hành chính", "computer operator", "data analyst", "phân tích dữ liệu", "phan tich du lieu",
        "business analyst", "phân tích nghiệp vụ", "financial analyst", "power bi", "tableau",
        "workforce management", "wfm", "dashboard", "data processing", "xử lý dữ liệu",
        "operations analyst", "bi analyst", "audit", "kiểm toán", "thuế", "tax",
    )
    return bool(re.search(r"\bmis\b", haystack)) or any(term in haystack for term in target_terms)


def translate_and_normalize_title(
    original_title: str,
    description: str = "",
) -> Dict[str, str]:
    """
    Preserve original_job_title and return:
    - vietnamese_job_title
    - english_normalized_job_title
    - job_category
    - related_job_keywords
    """
    raw_title = (original_title or "").strip()
    if not raw_title:
        return {
            "original_job_title": "",
            "vietnamese_job_title": "",
            "english_normalized_job_title": "",
            "job_category": "Excel and Data Entry",
            "related_job_keywords": "",
        }

    cleaned = _clean_title_for_match(raw_title)
    cleaned_ascii = strip_vietnamese_accents(cleaned)

    # 1. Exact/Alias dictionary match (accent-insensitive for accurate VN matching)
    best_mapping: Optional[TitleMapping] = None
    best_score = 0.0
    for item in TITLE_DICTIONARY:
        for alias in item.aliases:
            if alias == cleaned_ascii or alias == cleaned:
                best_mapping = item
                best_score = 100.0
                break
            if alias in cleaned_ascii:
                score = 92.0 + min(len(alias) / 10.0, 5.0)
            else:
                score = fuzz.token_set_ratio(cleaned_ascii, alias) * 0.65 + fuzz.token_sort_ratio(cleaned_ascii, alias) * 0.35
            if score > best_score:
                best_score = score
                best_mapping = item
        if best_score == 100.0:
            break

    is_vi = _has_vietnamese_diacritics(raw_title)

    if best_mapping and best_score >= 76.0:
        vi_title = raw_title if is_vi else best_mapping.vietnamese_title
        en_title = best_mapping.english_title
        category = best_mapping.category
        keywords = list(best_mapping.keywords)
    else:
        # 2. Fallback token translation & domain classification
        category = _infer_category(cleaned, description)
        if is_vi:
            vi_title = raw_title
            en_title = _translate_vi_to_en(cleaned, category)
        else:
            en_title = _normalize_english_casing(raw_title)
            vi_title = _translate_en_to_vi(cleaned)
        keywords = _extract_related_keywords(cleaned, description, category)

    # Ensure extra domain keywords discovered in description are appended
    extra_kw = _extract_related_keywords(cleaned, description, category)
    merged_kw = []
    for kw in [*keywords, *extra_kw]:
        if kw and kw not in merged_kw:
            merged_kw.append(kw)

    return {
        "original_job_title": raw_title,
        "vietnamese_job_title": vi_title,
        "english_normalized_job_title": en_title,
        "job_category": category,
        "related_job_keywords": ", ".join(merged_kw[:10]),
    }


def _infer_category(cleaned_title: str, description: str) -> str:
    text = f"{cleaned_title} {description[:500].lower()}"
    if any(k in text for k in ("power bi", "tableau", "data analyst", "business analyst", "financial analyst", "advanced excel", "visualization", "wfm", "workforce management", "phân tích dữ liệu", "phân tích nghiệp vụ", "phân tích tài chính")):
        return "Advanced Excel and Analytics"
    if re.search(r"\bmis\b", text) or any(k in text for k in ("reporting analyst", "dashboard", "operations analyst", "business operations", "báo cáo quản trị", "phân tích vận hành")):
        return "MIS and Reporting"
    if any(k in text for k in ("account", "kế toán", "ke toan", "finance", "tài chính", "tai chinh", "billing", "receivable", "payable", "công nợ", "thuế", "kiểm toán")):
        return "Accounts and Finance"
    return "Excel and Data Entry"


def _translate_vi_to_en(cleaned_vi: str, category: str) -> str:
    for vi_phrase, en_phrase in _VI_EN_TOKENS:
        if vi_phrase in cleaned_vi:
            if any(lvl in cleaned_vi for lvl in ("trưởng nhóm", "lead")):
                return f"Lead {en_phrase}"
            if any(lvl in cleaned_vi for lvl in ("cao cấp", "senior")):
                return f"Senior {en_phrase}"
            if any(lvl in cleaned_vi for lvl in ("quản lý", "trưởng phòng", "manager")):
                return f"{en_phrase} Manager"
            if any(lvl in cleaned_vi for lvl in ("thực tập", "intern")):
                return f"{en_phrase} Intern"
            return en_phrase
    fallback_by_cat = {
        "Accounts and Finance": "Accounts & Finance Executive",
        "MIS and Reporting": "MIS & Reporting Executive",
        "Advanced Excel and Analytics": "Data & Excel Analyst",
        "Excel and Data Entry": "Data Entry & Back Office Executive",
    }
    return fallback_by_cat.get(category, "Back Office & Data Executive")


def _translate_en_to_vi(cleaned_en: str) -> str:
    translated_parts: List[str] = []
    remaining = cleaned_en
    for en_tok, vi_tok in _EN_VI_TOKENS:
        if re.search(rf"\b{re.escape(en_tok)}\b", remaining):
            if vi_tok not in translated_parts:
                translated_parts.append(vi_tok)
    if translated_parts:
        return " ".join(translated_parts)
    return f"Nhân viên {cleaned_en.title()}"


def _normalize_english_casing(raw_title: str) -> str:
    acronyms = {"MIS", "BI", "WFM", "KPI", "VBA", "SQL", "AR", "AP", "HR", "IT", "QA"}
    words = []
    for tok in raw_title.strip().split():
        up = tok.upper().strip(",.()")
        if up in acronyms:
            words.append(up)
        else:
            words.append(tok.capitalize())
    return " ".join(words)


def _extract_related_keywords(cleaned_title: str, description: str, category: str) -> List[str]:
    text = f"{cleaned_title} {description[:1200].lower()}"
    candidate_terms = (
        "excel", "vba", "power bi", "sql", "python", "tableau", "misa", "sap", "erp",
        "kế toán", "nhập liệu", "báo cáo", "mis", "công nợ", "hóa đơn", "tài chính",
        "phân tích dữ liệu", "vlookup", "pivot table", "chứng từ", "hành chính",
    )
    found = [t for t in candidate_terms if t in text]
    if not found:
        found = list(TARGET_JOB_CATEGORIES.get(category, ["Excel", "Reporting"])[:3])
    return found
