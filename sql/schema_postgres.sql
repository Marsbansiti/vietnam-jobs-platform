-- PostgreSQL 16 Production Schema for Vietnam Job Portal & Company Recruitment Intelligence Platform

CREATE TABLE IF NOT EXISTS provinces (
    id SERIAL PRIMARY KEY,
    historical_code VARCHAR(24) UNIQUE NOT NULL,
    historical_name_vi VARCHAR(120) NOT NULL,
    historical_name_en VARCHAR(120) NOT NULL,
    current_code VARCHAR(24) NOT NULL,
    current_name_vi VARCHAR(120) NOT NULL,
    current_name_en VARCHAR(120) NOT NULL,
    region VARCHAR(120) NOT NULL,
    slug VARCHAR(80) NOT NULL,
    is_merged BOOLEAN NOT NULL DEFAULT FALSE,
    merge_note TEXT
);
CREATE INDEX IF NOT EXISTS ix_provinces_current_code ON provinces (current_code);

CREATE TABLE IF NOT EXISTS sources (
    source_id VARCHAR(64) PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    base_url VARCHAR(255) NOT NULL,
    portal_type VARCHAR(40) NOT NULL,
    access_method VARCHAR(40) NOT NULL,
    rate_limit_rpm INTEGER NOT NULL DEFAULT 30,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    robots_status VARCHAR(64),
    notes TEXT,
    last_collected_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS companies (
    company_id SERIAL PRIMARY KEY,
    company_name VARCHAR(255) NOT NULL,
    normalized_name VARCHAR(255) NOT NULL,
    tax_code_mst VARCHAR(32),
    official_website VARCHAR(500),
    official_domain VARCHAR(255),
    industry VARCHAR(255),
    company_description TEXT,
    company_size VARCHAR(120),
    province_city VARCHAR(120),
    historical_province VARCHAR(120),
    current_province VARCHAR(120),
    province_code VARCHAR(24),
    address TEXT,
    official_career_page VARCHAR(500),
    linkedin_company_url VARCHAR(500),
    linkedin_careers_url VARCHAR(500),
    linkedin_verified BOOLEAN NOT NULL DEFAULT FALSE,
    public_hr_email VARCHAR(255),
    public_recruitment_email VARCHAR(255),
    public_careers_email VARCHAR(255),
    published_business_contact TEXT,
    verification_status VARCHAR(64) NOT NULL DEFAULT 'Unverified',
    source_portal VARCHAR(120),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_companies_normalized_name ON companies (normalized_name);
CREATE INDEX IF NOT EXISTS ix_companies_official_domain ON companies (official_domain);
CREATE INDEX IF NOT EXISTS ix_companies_linkedin_url ON companies (linkedin_company_url);
CREATE INDEX IF NOT EXISTS ix_companies_mst ON companies (tax_code_mst);

CREATE TABLE IF NOT EXISTS company_contacts (
    id SERIAL PRIMARY KEY,
    company_id INTEGER NOT NULL REFERENCES companies(company_id) ON DELETE CASCADE,
    company_name VARCHAR(255) NOT NULL,
    official_website VARCHAR(500),
    official_domain VARCHAR(255),
    linkedin_company_url VARCHAR(500),
    hr_email VARCHAR(255),
    recruitment_email VARCHAR(255),
    careers_email VARCHAR(255),
    jobs_email VARCHAR(255),
    talent_acquisition_email VARCHAR(255),
    general_company_email VARCHAR(255),
    public_recruiter_name VARCHAR(255),
    recruiter_job_title VARCHAR(255),
    public_linkedin_profile_url VARCHAR(500),
    email_source_url VARCHAR(500),
    email_type VARCHAR(64),
    verification_status VARCHAR(64) NOT NULL DEFAULT 'Unverified',
    discovery_date TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_company_contacts_company_id ON company_contacts (company_id);

CREATE TABLE IF NOT EXISTS company_emails (
    id SERIAL PRIMARY KEY,
    company_id INTEGER NOT NULL REFERENCES companies(company_id) ON DELETE CASCADE,
    company_name VARCHAR(255) NOT NULL,
    official_domain VARCHAR(255),
    email_address VARCHAR(255) NOT NULL,
    email_type VARCHAR(64) NOT NULL,
    email_source_url VARCHAR(500),
    is_domain_matched BOOLEAN NOT NULL DEFAULT FALSE,
    mx_valid BOOLEAN NOT NULL DEFAULT FALSE,
    verification_status VARCHAR(64) NOT NULL DEFAULT 'Syntax Valid',
    discovery_date TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_company_email UNIQUE (company_id, email_address)
);
CREATE INDEX IF NOT EXISTS ix_company_emails_company_id ON company_emails (company_id);
CREATE INDEX IF NOT EXISTS ix_company_emails_address ON company_emails (email_address);

CREATE TABLE IF NOT EXISTS jobs (
    id SERIAL PRIMARY KEY,
    job_id VARCHAR(128) NOT NULL,
    dedup_hash VARCHAR(64) UNIQUE NOT NULL,
    original_job_title VARCHAR(350) NOT NULL,
    vietnamese_job_title VARCHAR(350) NOT NULL,
    english_normalized_job_title VARCHAR(350) NOT NULL,
    job_category VARCHAR(120) NOT NULL,
    related_job_keywords TEXT,
    company_id INTEGER REFERENCES companies(company_id) ON DELETE SET NULL,
    company_name VARCHAR(255) NOT NULL,
    company_industry VARCHAR(255),
    company_description TEXT,
    complete_job_description TEXT,
    job_requirements TEXT,
    required_qualifications TEXT,
    required_experience VARCHAR(255),
    salary_min DOUBLE PRECISION,
    salary_max DOUBLE PRECISION,
    currency VARCHAR(16),
    salary_raw VARCHAR(255),
    employment_type VARCHAR(120),
    working_hours VARCHAR(255),
    province_city VARCHAR(120),
    historical_province VARCHAR(120),
    current_province VARCHAR(120),
    province_code VARCHAR(24),
    district_location VARCHAR(255),
    job_posting_date VARCHAR(32),
    application_deadline VARCHAR(32),
    job_vacancy_url VARCHAR(700) UNIQUE NOT NULL,
    original_job_portal VARCHAR(120) NOT NULL,
    company_website VARCHAR(500),
    official_company_career_page VARCHAR(500),
    public_recruitment_email VARCHAR(255),
    public_hr_email VARCHAR(255),
    public_careers_email VARCHAR(255),
    public_hiring_contact_email VARCHAR(255),
    public_company_contact_email VARCHAR(255),
    contact_person_name VARCHAR(255),
    contact_person_title VARCHAR(255),
    completeness_score INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    raw_payload_json TEXT
);
CREATE INDEX IF NOT EXISTS ix_jobs_portal_external ON jobs (original_job_portal, job_id);
CREATE INDEX IF NOT EXISTS ix_jobs_province_cat ON jobs (current_province, job_category);

CREATE TABLE IF NOT EXISTS historical_jobs (
    id SERIAL PRIMARY KEY,
    archived_from_job_id INTEGER,
    job_id VARCHAR(128) NOT NULL,
    dedup_hash VARCHAR(64) NOT NULL,
    original_job_title VARCHAR(350) NOT NULL,
    vietnamese_job_title VARCHAR(350) NOT NULL,
    english_normalized_job_title VARCHAR(350) NOT NULL,
    job_category VARCHAR(120) NOT NULL,
    company_id INTEGER,
    company_name VARCHAR(255) NOT NULL,
    province_city VARCHAR(120),
    job_posting_date VARCHAR(32),
    application_deadline VARCHAR(32),
    job_vacancy_url VARCHAR(700) NOT NULL,
    original_job_portal VARCHAR(120) NOT NULL,
    complete_job_description TEXT,
    archived_reason VARCHAR(120) NOT NULL DEFAULT 'expired_deadline',
    archived_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_historical_jobs_dedup ON historical_jobs (dedup_hash);

CREATE TABLE IF NOT EXISTS collection_checkpoints (
    id SERIAL PRIMARY KEY,
    source_id VARCHAR(64) NOT NULL,
    checkpoint_key VARCHAR(255) NOT NULL,
    last_page INTEGER NOT NULL DEFAULT 0,
    cursor_token VARCHAR(255),
    status VARCHAR(32) NOT NULL DEFAULT 'in_progress',
    records_collected INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_source_checkpoint UNIQUE (source_id, checkpoint_key)
);

CREATE TABLE IF NOT EXISTS source_collection_logs (
    id SERIAL PRIMARY KEY,
    run_id VARCHAR(64) NOT NULL,
    source_id VARCHAR(64) NOT NULL,
    source_name VARCHAR(120) NOT NULL,
    query VARCHAR(255),
    province VARCHAR(120),
    status VARCHAR(32) NOT NULL,
    pages_fetched INTEGER NOT NULL DEFAULT 0,
    jobs_found INTEGER NOT NULL DEFAULT 0,
    jobs_inserted INTEGER NOT NULL DEFAULT 0,
    jobs_updated INTEGER NOT NULL DEFAULT 0,
    duplicates_skipped INTEGER NOT NULL DEFAULT 0,
    error_message TEXT,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_source_logs_run_id ON source_collection_logs (run_id);
CREATE INDEX IF NOT EXISTS ix_source_logs_source_id ON source_collection_logs (source_id);
