"""SQLAlchemy ORM models compatible with both PostgreSQL and SQLite."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Province(Base):
    __tablename__ = "provinces"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    historical_code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False)
    historical_name_vi: Mapped[str] = mapped_column(String(120), nullable=False)
    historical_name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    current_code: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    current_name_vi: Mapped[str] = mapped_column(String(120), nullable=False)
    current_name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    region: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), nullable=False)
    is_merged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    merge_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class Source(Base):
    __tablename__ = "sources"

    source_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    base_url: Mapped[str] = mapped_column(String(255), nullable=False)
    portal_type: Mapped[str] = mapped_column(String(40), nullable=False)
    access_method: Mapped[str] = mapped_column(String(40), nullable=False)
    rate_limit_rpm: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    robots_status: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_collected_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class Company(Base):
    __tablename__ = "companies"

    company_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    company_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    normalized_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    tax_code_mst: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    official_website: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    official_domain: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    industry: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    company_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    company_size: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    province_city: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    historical_province: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    current_province: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    province_code: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    official_career_page: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    linkedin_company_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True, index=True)
    linkedin_careers_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    linkedin_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    public_hr_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    public_recruitment_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    public_careers_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    published_business_contact: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(String(64), default="Unverified", nullable=False)
    source_portal: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    contacts: Mapped[list["CompanyContact"]] = relationship(back_populates="company", cascade="all, delete-orphan")
    emails: Mapped[list["CompanyEmail"]] = relationship(back_populates="company", cascade="all, delete-orphan")
    jobs: Mapped[list["Job"]] = relationship(back_populates="company")


class CompanyContact(Base):
    """Exact Section 10.E company contact enrichment table."""

    __tablename__ = "company_contacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.company_id", ondelete="CASCADE"), nullable=False, index=True)
    company_name: Mapped[str] = mapped_column(String(255), nullable=False)
    official_website: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    official_domain: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    linkedin_company_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    hr_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    recruitment_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    careers_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    jobs_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    talent_acquisition_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    general_company_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    public_recruiter_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    recruiter_job_title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    public_linkedin_profile_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    email_source_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    email_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(64), default="Unverified", nullable=False)
    discovery_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    company: Mapped["Company"] = relationship(back_populates="contacts")


class CompanyEmail(Base):
    """Stores multiple verified public recruitment email addresses per company with evidence."""

    __tablename__ = "company_emails"
    __table_args__ = (UniqueConstraint("company_id", "email_address", name="uq_company_email"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.company_id", ondelete="CASCADE"), nullable=False, index=True)
    company_name: Mapped[str] = mapped_column(String(255), nullable=False)
    official_domain: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    email_address: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    email_type: Mapped[str] = mapped_column(String(64), nullable=False)
    email_source_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    is_domain_matched: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    mx_valid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(64), default="Syntax Valid", nullable=False)
    discovery_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    company: Mapped["Company"] = relationship(back_populates="emails")


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        Index("ix_jobs_portal_external", "original_job_portal", "job_id"),
        Index("ix_jobs_province_cat", "current_province", "job_category"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(String(128), nullable=False)
    dedup_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    original_job_title: Mapped[str] = mapped_column(String(350), nullable=False)
    vietnamese_job_title: Mapped[str] = mapped_column(String(350), nullable=False)
    english_normalized_job_title: Mapped[str] = mapped_column(String(350), nullable=False)
    job_category: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    related_job_keywords: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    company_id: Mapped[Optional[int]] = mapped_column(ForeignKey("companies.company_id", ondelete="SET NULL"), nullable=True, index=True)
    company_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    company_industry: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    company_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    complete_job_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    job_requirements: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    required_qualifications: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    required_experience: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    salary_min: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    salary_max: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    currency: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    salary_raw: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    employment_type: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    working_hours: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    province_city: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    historical_province: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    current_province: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    province_code: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    district_location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    job_posting_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    application_deadline: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    job_vacancy_url: Mapped[str] = mapped_column(String(700), unique=True, nullable=False)
    original_job_portal: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    company_website: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    official_company_career_page: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    public_recruitment_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    public_hr_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    public_careers_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    public_hiring_contact_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    public_company_contact_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    contact_person_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    contact_person_title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    completeness_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    raw_payload_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    company: Mapped[Optional["Company"]] = relationship(back_populates="jobs")


class HistoricalJob(Base):
    """Separate storage for expired / archived vacancies."""

    __tablename__ = "historical_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    archived_from_job_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    job_id: Mapped[str] = mapped_column(String(128), nullable=False)
    dedup_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    original_job_title: Mapped[str] = mapped_column(String(350), nullable=False)
    vietnamese_job_title: Mapped[str] = mapped_column(String(350), nullable=False)
    english_normalized_job_title: Mapped[str] = mapped_column(String(350), nullable=False)
    job_category: Mapped[str] = mapped_column(String(120), nullable=False)
    company_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    company_name: Mapped[str] = mapped_column(String(255), nullable=False)
    province_city: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    job_posting_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    application_deadline: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    job_vacancy_url: Mapped[str] = mapped_column(String(700), nullable=False)
    original_job_portal: Mapped[str] = mapped_column(String(120), nullable=False)
    complete_job_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    archived_reason: Mapped[str] = mapped_column(String(120), default="expired_deadline", nullable=False)
    archived_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class CollectionCheckpoint(Base):
    __tablename__ = "collection_checkpoints"
    __table_args__ = (UniqueConstraint("source_id", "checkpoint_key", name="uq_source_checkpoint"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    checkpoint_key: Mapped[str] = mapped_column(String(255), nullable=False)
    last_page: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cursor_token: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="in_progress", nullable=False)
    records_collected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class SourceCollectionLog(Base):
    __tablename__ = "source_collection_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    source_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    source_name: Mapped[str] = mapped_column(String(120), nullable=False)
    query: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    province: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)  # success | skipped | blocked | failed
    pages_fetched: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    jobs_found: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    jobs_inserted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    jobs_updated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicates_skipped: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
