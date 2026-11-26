# System Architecture & Data Flow

## End-to-End Pipeline Diagram

```mermaid
flowchart TD
    S["0. Init & Geo Seed<br/>63->34 Provinces + 29 Sources"] --> C["1. Seed Local Employers<br/>Curated + YellowPages VN + DoanhNghiep.vn"]
    C --> P1["2a. JSON API Connectors<br/>VietnamWorks, TopDev"]
    C --> P2["2b. SSR & HTML/JSON-LD<br/>Glints, CareerViet, 123Job, Vieclam24h, etc."]
    C --> P3["2c. Aggregators & Career Pages<br/>Indeed VN, Jooble, Employer Websites"]
    P1 & P2 & P3 --> T["3. Translate & Normalize<br/>VI<->EN Titles, Salaries, Dates, 63->34 Provinces"]
    T --> D{"4. Deduplicate &<br/>Deadline Check"}
    D -->|Active| J["Upsert jobs & companies<br/>Keep Highest Completeness Score"]
    D -->|Expired| H["Archive to historical_jobs"]
    J --> E["5. Company & LinkedIn Research<br/>Official Website Crawl, MX Check, LinkedIn Match"]
    E --> X["6. Export Engine<br/>10 CSV & Multi-Sheet Excel Workbooks"]
```

## Pipeline Stages

1. **Initialization & Geographic Seeding (`database.py`, `provinces.py`):** Creates all tables and seeds **63 historical provinces** mapped to **34 current units** alongside all **29 source definitions**.
2. **Company Seed Ingestion (`company_careers.py`):** Loads curated multinational/Vietnamese employers and optional workspace business registries for immediate MST and domain resolution.
3. **Resumable Multi-Portal Collection (`pipeline.py`, `connectors/*`):**
   - Enforces `robots.txt` (`RESPECT_ROBOTS_TXT=true`), per-domain pacing, and `tenacity` exponential backoff (`http_client.py`).
   - Persists page/cursor state in `collection_checkpoints` and per-run execution stats in `source_collection_logs`.
4. **Vietnamese Translation & Normalization (`translator.py`, `normalizer.py`):**
   - Preserves `original_job_title`, computes `vietnamese_job_title` and `english_normalized_job_title`, classifies into the 4 target categories, and parses VND/USD salaries and dates.
5. **Cross-Portal Deduplication & Historical Archival (`deduplication.py`):**
   - Computes SHA-256 `(normalized_company | normalized_title | current_province)` plus RapidFuzz matching (`>= 90` title similarity inside the same employer/province).
   - Retains richer fields across portals and moves expired vacancies into `historical_jobs`.
6. **Company & LinkedIn Intelligence (`linkedin_research.py`, `email_discovery.py`):**
   - Inspects employer homepages, `/careers`, `/tuyen-dung`, and `/contact` pages for public corporate emails and LinkedIn company links.
   - Filters out freemail domains and invalid/CDN tokens, checks DNS MX records, verifies official domain matches, and stores `email_source_url`.
7. **Multi-Format Exports (`exporter.py`):**
   - Produces all Section 8 (`vietnam_jobs.*`, `vietnam_companies.*`, `vietnam_recruitment_emails.*`) and Section 10 (`vietnam_company_linkedin.xlsx`, `vietnam_hr_emails.xlsx`, `vietnam_recruitment_contacts.xlsx`, `vietnam_company_master.xlsx`) files.
