"""Apache Airflow DAG for scheduled incremental Vietnam job & company collection."""

from __future__ import annotations

from datetime import datetime, timedelta

try:
    from airflow import DAG
    from airflow.operators.bash import BashOperator
except ImportError:
    # Allows syntax validation and local testing even when apache-airflow is not installed
    DAG = None  # type: ignore
    BashOperator = None  # type: ignore


DEFAULT_ARGS = {
    "owner": "data-engineering",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}


def build_dag():
    if DAG is None or BashOperator is None:
        return None

    with DAG(
        dag_id="vietnam_jobs_incremental_pipeline",
        default_args=DEFAULT_ARGS,
        description="Incremental Vietnam job portals, career pages, LinkedIn verification & exports",
        schedule="0 */6 * * *",
        start_date=datetime(2026, 1, 1),
        catchup=False,
        max_active_runs=1,
        tags=["vietnam", "jobs", "recruitment", "postgresql"],
    ) as dag:
        init_db = BashOperator(
            task_id="init_db_and_seed",
            bash_command="python /app/run.py init-db && python /app/run.py seed-companies",
        )

        collect_api_portals = BashOperator(
            task_id="collect_api_portals",
            bash_command="python /app/run.py collect --sources vietnamworks topdev glints careerviet --max-pages 10",
        )

        collect_html_and_feeds = BashOperator(
            task_id="collect_html_and_feeds",
            bash_command="python /app/run.py collect --sources 123job careerlink viecngay vieclam24h ybox hoteljob cake joboko indeed_vn company_career_pages --max-pages 5",
        )

        enrich_companies = BashOperator(
            task_id="enrich_companies_and_linkedin",
            bash_command="python /app/run.py enrich --limit 500",
        )

        archive_expired = BashOperator(
            task_id="archive_expired_vacancies",
            bash_command="python /app/run.py archive-expired",
        )

        export_reports = BashOperator(
            task_id="export_csv_and_excel",
            bash_command="python /app/run.py export",
        )

        init_db >> [collect_api_portals, collect_html_and_feeds] >> enrich_companies >> archive_expired >> export_reports
        return dag


dag = build_dag()
