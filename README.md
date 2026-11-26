<div align="center">

# 🇻🇳 Vietnam Job Portal & Company Recruitment Intelligence Platform

**Nationwide Vietnamese job vacancy collection, bilingual title normalization, employer deduplication, public HR/recruitment email discovery, and LinkedIn company verification.**

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-336791?logo=postgresql&logoColor=white)](sql/schema_postgres.sql)
[![SQLAlchemy 2.x](https://img.shields.io/badge/SQLAlchemy-2.x-D71F00)](src/vn_jobs/models.py)
[![Apache Airflow](https://img.shields.io/badge/Apache%20Airflow-2.9%2B-017CEE?logo=apacheairflow&logoColor=white)](airflow/dags/vietnam_jobs_dag.py)
[![Docker Ready](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](docker-compose.yml)
[![Pytest](https://img.shields.io/badge/Tests-15%20Passing-2EA44F?logo=pytest&logoColor=white)](tests/)

[Architecture](#architecture) • [Coverage & Roles](#target-roles--bilingual-translation) • [Data Sources](#data-sources-29-configured) • [Quick Start](#quick-start) • [Docker & Airflow](#docker--airflow-deployment) • [Exports](#export-deliverables)

</div>

---

> [!IMPORTANT]
> **Compliance & Anti-Guessing Policy:** This platform respects `robots.txt`, rate limits, and WAF/login boundaries. It **never** bypasses CAPTCHAs, Cloudflare challenges, or LinkedIn authwalls, **never** guesses email addresses (`hr@domain` / `careers@domain`), and filters out personal freemail domains (`gmail.com`, `yahoo.com`, etc.). Every saved email records its public `email_source_url` and DNS MX / domain-match verification status.

---

## Overview

The **Vietnam Job Portal & Company Recruitment Intelligence Platform** is an automated Python data engineering pipeline built to collect, translate, deduplicate, enrich, and export Vietnamese recruitment and company intelligence across **all 63 historical provinces/cities** mapped cleanly to Vietnam's **34 current administrative units** (effective July 2025).

### Key Capabilities

| Capability | Implementation Details |
| :--- | :--- |
| **Nationwide Geo-Normalization** | Maps all **63 historical provinces** & urban districts (`Bình Dương`, `Quảng Nam`, `Kiên Giang`, `Quận Tân Bình`, etc.) to **34 current units** (`src/vn_jobs/provinces.py`). |
| **Bilingual Title Translation** | Preserves `original_job_title`, normalizes English titles, translates into accurate Vietnamese recruitment terms, classifies into 4 domains, and extracts keywords (`src/vn_jobs/translator.py`). |
| **Cross-Portal Deduplication** | Deduplicates employers by domain, LinkedIn URL, MST tax code, and normalized Vietnamese name; deduplicates vacancies via canonical URL, SHA-256 fingerprint, and RapidFuzz matching keeping the highest-completeness record (`src/vn_jobs/deduplication.py`). |
| **Historical Expired Archival** | Routes expired vacancies (`application_deadline < today`) automatically into a dedicated `historical_jobs` table separated from active postings. |
| **Company & LinkedIn Research** | Crawls permitted employer websites/career pages, extracts public HR/careers/recruitment emails, validates DNS MX records via `dnspython`, cross-checks domains, and verifies official LinkedIn company profiles (`src/vn_jobs/linkedin_research.py`). |
| **Crash-Safe Incremental Runs** | Tracks page/cursor checkpoints (`collection_checkpoints`) and per-source execution metrics (`source_collection_logs`) for resumable scheduled runs. |
| **Dual Database Resilience** | Native PostgreSQL 16 schema (`sql/schema_postgres.sql`) + SQLAlchemy 2.x ORM (`src/vn_jobs/models.py`) with automatic SQLite WAL fallback when local Postgres is offline. |

---

## Architecture

```mermaid
flowchart LR
    A["28 VN Portals & Feeds<br/>+ Company Career Pages"] --> B["Resilient HTTP Client<br/>robots.txt + Rate Limit + Retry"]
    B --> C["Bilingual Translator &<br/>63->34 Province Mapper"]
    C --> D["Cross-Portal Dedup<br/>SHA-256 + RapidFuzz"]
    D -->|Active| E[("PostgreSQL / SQLite<br/>jobs & companies")]
    D -->|Expired| F[("historical_jobs<br/>Archived Table")]
    E --> G["Company Website Crawler<br/>MX Check & LinkedIn Verify"]
    G --> H[("company_contacts &<br/>company_emails")]
    E --> I["Pandas + OpenPyXL<br/>Exporter"]
    H --> I
    I --> J["10 CSV & Multi-Tab<br/>Excel Deliverables"]
```

For deeper module internals and database entity diagrams, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md).

---

## Target Roles & Bilingual Translation

Focused on **4 core functional domains** and **40 designated target roles** (plus Vietnamese equivalents):

<details>
<summary><strong>Click to expand all 40 target positions & translation examples</strong></summary>

| Domain | Core Target Roles |
| :--- | :--- |
| **Excel & Data Entry** | Data Entry Operator, Data Entry Executive, Excel Operator, MIS Assistant, Back Office Executive, Computer Operator, Office Assistant, Data Processing Executive, Documentation Executive, Reporting Assistant |
| **Accounts & Finance** | Accounts Assistant, Accounts Executive, Junior Accountant, Account Associate, Finance Executive, Billing Executive, Accounts Receivable Executive, Accounts Payable Executive, Financial Data Entry Operator, Finance & MIS Executive |
| **MIS & Reporting** | MIS Executive, MIS Analyst, MIS Coordinator, Reporting Analyst, Data Reporting Executive, Business Reporting Executive, MIS Specialist, Operations Analyst, Business Operations Executive, Dashboard Reporting Executive |
| **Advanced Excel & Analytics** | Advanced Excel Specialist, Excel Analyst, Data Analyst, Business Analyst, Financial Analyst, Operations Data Analyst, Reporting Specialist, Data Visualization Analyst, Power BI Analyst, Workforce Management Analyst |

**Translation Examples (`src/vn_jobs/translator.py`):**
- `Data Entry Operator` → **Nhân viên nhập liệu**
- `MIS Executive` → **Nhân viên MIS**
- `Accounts Executive` → **Chuyên viên kế toán**
- `Excel Operator` → **Nhân viên xử lý dữ liệu Excel**
- `Kế toán công nợ` → **Accounts Receivable / Payable Executive** (`original_job_title` preserved)

</details>

---

## Data Sources (29 Configured)

All **28 named recruitment portals** plus **Official Company Career Pages** are registered in `src/vn_jobs/config.py` and `src/vn_jobs/connectors/`:

| Tier / Access Mechanism | Configured Sources |
| :--- | :--- |
| **Public JSON APIs** | VietnamWorks (`ms.vietnamworks.com`), TopDev (`api.topdev.vn`), Viblo Jobs |
| **SSR (`__NEXT_DATA__`) & HTML / JSON-LD** | Glints, CareerViet, 123Job, Vieclam24h, CareerLink, ViecNgay, Ybox, Hoteljob, Cake, Joboko, HRchannels, Navigos Search, Tuổi Trẻ Việc Làm, CareerJet, Devwork |
| **Aggregator & Guest Feeds** | Indeed Vietnam (`python-jobspy`), LinkedIn Jobs (public guest feed when unthrottled), Jooble (official REST API via `JOOBLE_API_KEY`) |
| **Partner-API / WAF-Gated Portals** | TopCV, ITviec, JobsGO, Timviec365, MyWork, Timviecnhanh, JobStreet *(logged transparently as `blocked` when `403`/WAF is encountered; never bypassed)* |
| **Direct Employer Websites** | Official Company Career Pages (`Schema.org/JobPosting` + `/careers` / `/tuyen-dung`), seeded with Vietnamese enterprise registries (`YellowPages VN`, `DoanhNghiep.vn`) |

---

## Initial Live Run Snapshot

> [!NOTE]
> Metrics below reflect a verified initial role-filtered collection run executed locally with SQLite fallback (`15/15` Pytest tests passing). Scaling toward **20,000+ unique vacancies** is supported via the included Airflow schedule, deeper pagination across open APIs (`VietnamWorks` and `TopDev` expose 23,000+ combined live listings), `--no-role-filter` mode, or partner API keys in `.env`.

| Metric | Observed Result |
| :--- | :--- |
| **Active Unique Vacancies** | `1,711` across `31` of `34` current Vietnamese provinces (`Hà Nội`: `630`, `TP. Hồ Chí Minh`: `584`, `Hải Phòng`: `46`, `Bắc Ninh`: `39`, etc.) |
| **Deduplicated Employers** | `2,061` companies (`60` enriched via live website/contact crawl) |
| **Public Corporate Emails** | `53` syntax/domain/MX-checked emails with recorded `email_source_url` |
| **Verified LinkedIn Profiles** | `10` verified company LinkedIn profiles linked from official employer domains |
| **Top Live Portals** | VietnamWorks (`871`), CareerViet (`276`), 123Job (`147`), Indeed VN (`106`), TopDev (`106`), Glints (`85`), Vieclam24h (`47`), LinkedIn Jobs (`37`), Company Career Pages (`18`) |

---

## Quick Start

### 1. Local Setup (Windows / macOS / Linux)

```bash
git clone https://github.com/Marsbansiti/vietnam-jobs-platform.git
cd vietnam-jobs-platform

# Create virtual environment with uv (or python -m venv .venv)
uv venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
uv pip install -e ".[dev]"

# Configure environment
cp .env.example .env            # Windows PowerShell: Copy-Item .env.example .env
```

### 2. Run the Pipeline CLI

```bash
python run.py init-db
python run.py seed-companies
python run.py collect --sources vietnamworks topdev glints careerviet 123job indeed_vn company_career_pages --max-pages 5
python run.py enrich --limit 200
python run.py archive-expired
python run.py export
python run.py status
```

Or execute everything in one command:

```bash
python run.py run-all --max-pages 5 --enrich-limit 200
```

### 3. Run Unit & Integration Tests

```bash
pytest -v
```

---

## Docker & Airflow Deployment

Launch **PostgreSQL 16**, **Apache Airflow 2.9** (running `airflow/dags/vietnam_jobs_dag.py` every 6 hours), and the **collector worker** together:

```bash
docker compose up --build -d
```

- **PostgreSQL 16:** `localhost:5432` (initialized with `sql/schema_postgres.sql`)
- **Airflow Web UI:** `http://localhost:8080`
- **Exports Directory:** Mounted to `./exports`

---

## Export Deliverables

Running `python run.py export` writes all **10 UTF-8 BOM CSV and multi-worksheet Excel workbooks** to `exports/`:

| File | Contents / Worksheets |
| :--- | :--- |
| `vietnam_jobs.csv` & `vietnam_jobs.xlsx` | `Jobs`, `Companies`, `Recruitment Contacts`, `Sources`, `Collection Statistics`, `Collection Logs`, `Historical Expired Jobs` |
| `vietnam_companies.csv` & `vietnam_companies.xlsx` | `Companies`, `Recruitment Contacts`, `Jobs`, `Sources`, `Collection Statistics` |
| `vietnam_recruitment_emails.csv` & `vietnam_recruitment_emails.xlsx` | `Recruitment Contacts`, `Company Contact Matrix`, `Companies`, `Sources`, `Collection Statistics` |
| `vietnam_company_linkedin.xlsx` | Verified LinkedIn company URLs, career links, industry, province, and verification status |
| `vietnam_hr_emails.xlsx` | Filtered HR, Recruitment, Careers, Jobs, and Talent Acquisition emails + evidence URLs |
| `vietnam_recruitment_contacts.xlsx` | Section 10.E `company_contacts` matrix + public recruiter roles + email evidence |
| `vietnam_company_master.xlsx` | Consolidated master workbook (`Companies`, `Company Contacts`, `Public Emails`, `LinkedIn Profiles`, `Collection Statistics`) |

---

## Project Structure

```text
vietnam_jobs_platform/
├── airflow/dags/
│   └── vietnam_jobs_dag.py          # 6-hour incremental Airflow orchestration DAG
├── docs/
│   ├── ARCHITECTURE.md              # Pipeline architecture & Mermaid diagrams
│   ├── DATABASE_SCHEMA.md           # PostgreSQL / SQLAlchemy schema reference
│   ├── INSTALLATION.md              # Local, Docker & scaling guide
│   └── SOURCES_AND_COMPLIANCE.md    # Portal access & anti-guessing email policy
├── sql/
│   └── schema_postgres.sql          # Native PostgreSQL 16 DDL + indexes
├── src/vn_jobs/
│   ├── connectors/                  # 29 portal & company career-page connectors
│   ├── config.py                    # Settings, 29 sources, 40 target roles
│   ├── database.py                  # PostgreSQL + SQLite fallback manager
│   ├── deduplication.py             # Employer & job dedup + historical archival
│   ├── email_discovery.py           # Zero-guessing extractor, domain & MX check
│   ├── exporter.py                  # Formatted multi-tab Excel & CSV exporters
│   ├── http_client.py               # robots.txt checker, rate limiter & retries
│   ├── linkedin_research.py         # LinkedIn company matcher & contact enricher
│   ├── logging_config.py            # Console & rotating file logs
│   ├── models.py                    # SQLAlchemy 2.x ORM definitions
│   ├── normalizer.py                # Salary, date, experience & completeness scoring
│   ├── pipeline.py                  # End-to-end incremental orchestrator
│   ├── provinces.py                 # 63 historical -> 34 current VN provinces
│   └── translator.py                # Vietnamese <-> English title normalization
├── tests/                           # Pytest unit & integration suite (15 tests)
├── .env.example
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml
└── run.py                           # CLI entry point
```

---

## Documentation

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Database Schema Reference](docs/DATABASE_SCHEMA.md)
- [Installation & Scaling Guide](docs/INSTALLATION.md)
- [Sources & Compliance Policy](docs/SOURCES_AND_COMPLIANCE.md)
