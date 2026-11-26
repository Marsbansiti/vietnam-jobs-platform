# Database Schema Reference

Native PostgreSQL 16 DDL lives in [`sql/schema_postgres.sql`](../sql/schema_postgres.sql) and mirrors the SQLAlchemy 2.x ORM definitions in [`src/vn_jobs/models.py`](../src/vn_jobs/models.py).

## Entity Relationship Overview

```mermaid
erDiagram
    companies ||--o{ jobs : "employs"
    companies ||--o{ company_contacts : "has contact profile"
    companies ||--o{ company_emails : "publishes emails"
    provinces {
        string historical_code PK
        string historical_name_vi
        string current_code
        string current_name_vi
        boolean is_merged
    }
    companies {
        int company_id PK
        string company_name
        string normalized_name
        string tax_code_mst
        string official_domain
        string linkedin_company_url
        boolean linkedin_verified
    }
    jobs {
        int id PK
        string job_id
        string dedup_hash UK
        string original_job_title
        string vietnamese_job_title
        string english_normalized_job_title
        string job_category
        int company_id FK
        string current_province
        string job_vacancy_url UK
    }
    company_contacts {
        int id PK
        int company_id FK
        string hr_email
        string recruitment_email
        string careers_email
        string email_source_url
        string verification_status
    }
    company_emails {
        int id PK
        int company_id FK
        string email_address
        string email_type
        boolean is_domain_matched
        boolean mx_valid
    }
```

## Table Summary

| Table | Purpose | Key Constraints / Indexes |
| :--- | :--- | :--- |
| `provinces` | 63 historical Vietnamese provinces mapped to 34 current administrative units | `historical_code` unique; indexed on `current_code` |
| `sources` | All 28 named portals + company career-page collector | `source_id` PK |
| `companies` | Deduplicated employers matched by domain, LinkedIn URL, MST, and normalized name | Indexed on `normalized_name`, `official_domain`, `linkedin_company_url`, `tax_code_mst` |
| `company_contacts` | Section 10.E contact matrix (`hr_email`, `recruitment_email`, `careers_email`, `jobs_email`, `talent_acquisition_email`, `general_company_email`, recruiter role, evidence URL) | FK `company_id -> companies.company_id` (`CASCADE`) |
| `company_emails` | 1:N verified public email evidence supporting multiple valid recruitment emails per company | Unique `(company_id, email_address)` |
| `jobs` | Active deduplicated vacancies with bilingual titles, salary, province, and contacts | Unique `dedup_hash`, `job_vacancy_url`; indexed on `(original_job_portal, job_id)` and `(current_province, job_category)` |
| `historical_jobs` | Archived / expired vacancies separated from active `jobs` | Indexed on `dedup_hash` |
| `collection_checkpoints` | Per-source page/cursor state for crash-safe resumption | Unique `(source_id, checkpoint_key)` |
| `source_collection_logs` | Per-run, per-source audit log (status, pages, inserted, updated, duplicates, errors) | Indexed on `run_id`, `source_id` |
