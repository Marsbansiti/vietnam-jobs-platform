# Installation & Operations Guide

## Prerequisites
- Python 3.11+ (tested on Python 3.11 & 3.14)
- Optional for production orchestration: PostgreSQL 16+, Docker Desktop, Apache Airflow 2.9+

## Local Setup (Windows PowerShell)
```powershell
cd vietnam_jobs_platform
uv venv .venv
.\.venv\Scripts\Activate.ps1
uv pip install -e ".[dev]"
Copy-Item .env.example .env
python run.py init-db
```

## Scaling Toward 20,000+ Unique Vacancies
1. Enable PostgreSQL via `docker compose up -d postgres` and set `DATABASE_URL` in `.env`.
2. Add any licensed API keys (`RAPIDAPI_JSEARCH_KEY`, `SERPAPI_KEY`, `JOOBLE_API_KEY`, or partner portal tokens) in `.env`.
3. Schedule incremental collection via Airflow (`airflow/dags/vietnam_jobs_dag.py`, every 6 hours) or run high-page sweeps:
```powershell
python run.py collect --sources vietnamworks topdev glints careerviet 123job indeed_vn company_career_pages --max-pages 50 --no-role-filter
python run.py enrich --limit 1000
python run.py export
```

## Running Tests
```powershell
pytest -v
```
