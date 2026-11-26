"""Tests for 63->34 Vietnamese province resolution, salary/date normalizers, and job title translation."""

from __future__ import annotations

from vn_jobs.config import PORTAL_CATALOG, TARGET_JOB_CATEGORIES
from vn_jobs.normalizer import is_deadline_expired, normalize_date, normalize_salary
from vn_jobs.provinces import (
    PROVINCES_63_TO_34,
    get_all_34_current_provinces,
    resolve_province,
)
from vn_jobs.translator import is_relevant_target_role, translate_and_normalize_title


def test_provinces_63_to_34_exact_counts():
    assert len(PROVINCES_63_TO_34) == 63
    current = get_all_34_current_provinces()
    assert len(current) == 34

    # Historical merged locations resolve cleanly to current equivalents
    bd = resolve_province("Thủ Dầu Một, Bình Dương")
    assert bd["historical_province"] == "Bình Dương"
    assert bd["current_province"] == "TP. Hồ Chí Minh"
    assert bd["province_code"] == "VN-HCM"

    qn = resolve_province("Hội An, Quảng Nam")
    assert qn["historical_province"] == "Quảng Nam"
    assert qn["current_province"] == "Đà Nẵng"

    kg = resolve_province("Phú Quốc, Kiên Giang")
    assert kg["historical_province"] == "Kiên Giang"
    assert kg["current_province"] == "An Giang"

    hcm_dist = resolve_province("Quận Tân Bình")
    assert hcm_dist["current_province"] == "TP. Hồ Chí Minh"
    hn_dist = resolve_province("Quận Cầu Giấy")
    assert hn_dist["current_province"] == "Hà Nội"


def test_portal_and_role_catalog_completeness():
    # 28 named portals + company career pages = 29 sources
    assert len(PORTAL_CATALOG) == 29
    total_roles = sum(len(roles) for roles in TARGET_JOB_CATEGORIES.values())
    assert total_roles == 40


def test_prompt_examples_vietnamese_translation():
    examples = {
        "Data Entry Operator": "Nhân viên nhập liệu",
        "MIS Executive": "Nhân viên MIS",
        "Accounts Executive": "Chuyên viên kế toán",
        "Excel Operator": "Nhân viên xử lý dữ liệu Excel",
    }
    for orig, expected_vi in examples.items():
        res = translate_and_normalize_title(orig)
        assert res["original_job_title"] == orig
        assert res["vietnamese_job_title"] == expected_vi
        assert res["english_normalized_job_title"] == orig
        assert res["related_job_keywords"]


def test_vietnamese_to_english_translation_preserves_original():
    res = translate_and_normalize_title("Kế toán công nợ", "Theo dõi công nợ phải thu bằng Excel và MISA")
    assert res["original_job_title"] == "Kế toán công nợ"
    assert res["vietnamese_job_title"] == "Kế toán công nợ"
    assert res["job_category"] == "Accounts and Finance"
    assert "Account" in res["english_normalized_job_title"] or "Receivable" in res["english_normalized_job_title"]


def test_relevance_filter():
    assert is_relevant_target_role("Nhân viên nhập liệu Excel")
    assert is_relevant_target_role("Power BI Analyst")
    assert not is_relevant_target_role("Nhân viên bảo vệ ca đêm", "Canh gác cổng")


def test_salary_and_date_normalization():
    s1 = normalize_salary(salary_raw="12 - 18 triệu VNĐ")
    assert s1["salary_min"] == 12_000_000.0
    assert s1["salary_max"] == 18_000_000.0
    assert s1["currency"] == "VND"

    s2 = normalize_salary(salary_raw="$800 - $1,200 USD")
    assert s2["salary_min"] == 800.0
    assert s2["salary_max"] == 1200.0
    assert s2["currency"] == "USD"

    s3 = normalize_salary(salary_raw="Thương lượng")
    assert s3["salary_min"] is None

    s4 = normalize_salary(salary_min="*", salary_max="*", salary_raw="Negotiable")  # type: ignore[arg-type]
    assert s4["salary_min"] is None
    assert s4["salary_max"] is None

    assert normalize_date("25/11/2026") == "2026-11-25"
    assert is_deadline_expired("2025-01-10", reference_date="2026-11-26") is True
    assert is_deadline_expired("2027-01-10", reference_date="2026-11-26") is False
