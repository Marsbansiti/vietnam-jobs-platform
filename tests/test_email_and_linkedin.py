"""Tests for zero-guessing email extraction, validation, classification, and LinkedIn verification."""

from __future__ import annotations

from vn_jobs.email_discovery import (
    EmailDiscoveryEngine,
    classify_email_type,
    extract_clean_domain,
    extract_emails_from_text,
    is_valid_public_corporate_email,
    map_discovered_emails_to_columns,
)
from vn_jobs.linkedin_research import extract_linkedin_links_from_html, verify_linkedin_company_match


def test_email_extraction_filters_freemail_and_placeholders():
    raw_text = (
        "Send CV to careers@acmesolutions.vn or hr [at] acmesolutions [dot] vn. "
        "Do not send to personal.name@gmail.com, recruiter@yahoo.com, or test@example.com. "
        "Also ignore banner@2x.png."
    )
    emails = extract_emails_from_text(raw_text)
    assert emails == ["careers@acmesolutions.vn", "hr@acmesolutions.vn"]
    assert not is_valid_public_corporate_email("someone@gmail.com")
    assert not is_valid_public_corporate_email("hr@vietnamworks.com")
    assert not is_valid_public_corporate_email("select2@4.1.0-rc.0")


def test_email_classification_and_mapping_no_guessing():
    engine = EmailDiscoveryEngine(http_client=None, enable_mx=False)
    evaluated = engine.evaluate_emails(
        ["info@fpt.com.vn", "tuyendung@fpt.com.vn", "careers@fpt.com.vn"],
        source_url="https://fpt.com.vn/careers",
        official_domain="fpt.com.vn",
    )
    assert len(evaluated) == 3
    assert all(e.is_domain_matched for e in evaluated)

    mapped = map_discovered_emails_to_columns(evaluated)
    assert mapped["recruitment_email"] == "tuyendung@fpt.com.vn"
    assert mapped["careers_email"] == "careers@fpt.com.vn"
    assert mapped["general_company_email"] == "info@fpt.com.vn"
    # Never invented missing hr_email or jobs_email
    assert mapped["hr_email"] is None
    assert mapped["jobs_email"] is None

    empty_map = map_discovered_emails_to_columns([])
    assert empty_map["hr_email"] is None
    assert empty_map["recruitment_email"] is None
    assert empty_map["verification_status"] == "No Public Email Found"


def test_clean_domain_and_linkedin_verification():
    assert extract_clean_domain("https://www.vinamilk.com.vn/vi/tuyen-dung") == "vinamilk.com.vn"
    assert extract_clean_domain("https://www.linkedin.com/company/vinamilk") is None

    html = '<a href="https://www.linkedin.com/company/techcombank/">LI</a>'
    comp_url, _ = extract_linkedin_links_from_html(html)
    assert comp_url == "https://www.linkedin.com/company/techcombank"

    ok, status = verify_linkedin_company_match(
        company_name="Techcombank Vietnam",
        official_domain="techcombank.com",
        linkedin_company_url="https://www.linkedin.com/company/techcombank",
        linkedin_page_title="Techcombank",
        linkedin_page_website="https://techcombank.com",
        linkedin_location="Hanoi, Vietnam",
    )
    assert ok is True
    assert "Verified" in status

    mismatch_ok, mismatch_status = verify_linkedin_company_match(
        company_name="Techcombank Vietnam",
        official_domain="techcombank.com",
        linkedin_company_url="https://www.linkedin.com/company/totally-different-bakery",
        linkedin_page_title="Different Bakery LLC",
        linkedin_page_website="https://bakery.example.org",
        linkedin_location="Ohio, United States",
    )
    assert mismatch_ok is False
    assert "Mismatch" in mismatch_status
