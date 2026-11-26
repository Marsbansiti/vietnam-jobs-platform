"""CLI entry point for the Vietnam Job Portal & Company Recruitment Intelligence Platform."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from vn_jobs.config import Settings
from vn_jobs.database import DatabaseManager
from vn_jobs.exporter import VietnamJobsExporter
from vn_jobs.logging_config import configure_logging
from vn_jobs.pipeline import VietnamJobsPipeline


def main() -> int:
    parser = argparse.ArgumentParser(description="Vietnam Job Portal & Company Data Collection CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db", help="Initialize database schema and seed 63->34 provinces + 29 sources")
    sub.add_parser("seed-companies", help="Seed local Vietnam company registries into companies table")

    p_collect = sub.add_parser("collect", help="Run incremental job collection")
    p_collect.add_argument("--sources", nargs="*", help="Optional source IDs (e.g. vietnamworks topdev glints careerviet)")
    p_collect.add_argument("--max-pages", type=int, default=3, help="Max pages per query")
    p_collect.add_argument("--no-role-filter", action="store_true", help="Collect all roles without Excel/Accounts/MIS filter")
    p_collect.add_argument("--no-resume", action="store_true", help="Start fresh instead of resuming checkpoints")

    p_enrich = sub.add_parser("enrich", help="Discover public company HR emails and verify LinkedIn profiles")
    p_enrich.add_argument("--limit", type=int, default=200, help="Max companies to enrich in this batch")

    sub.add_parser("archive-expired", help="Move expired active vacancies to historical_jobs")
    sub.add_parser("export", help="Generate all CSV and Excel deliverables")
    sub.add_parser("status", help="Show database counts and backend status")

    p_all = sub.add_parser("run-all", help="Init DB, seed companies, collect, enrich, archive, and export")
    p_all.add_argument("--sources", nargs="*")
    p_all.add_argument("--max-pages", type=int, default=3)
    p_all.add_argument("--enrich-limit", type=int, default=150)

    args = parser.parse_args()
    settings = Settings()
    configure_logging(settings.log_dir)
    db = DatabaseManager(settings)
    pipeline = VietnamJobsPipeline(settings=settings, db_manager=db)

    if args.command == "init-db":
        db.init_db()
        print(json.dumps(pipeline.get_status(), indent=2))
        return 0

    if args.command == "seed-companies":
        db.init_db()
        print(json.dumps(pipeline.seed_company_directory(), indent=2))
        return 0

    if args.command == "collect":
        db.init_db()
        res = pipeline.collect_sources(
            source_ids=args.sources,
            max_pages=args.max_pages,
            filter_target_roles=not args.no_role_filter,
            resume_from_checkpoint=not args.no_resume,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if args.command == "enrich":
        res = pipeline.enrich_companies(limit=args.limit)
        print(json.dumps(res, indent=2))
        return 0

    if args.command == "archive-expired":
        print(json.dumps({"archived_expired": pipeline.archive_expired()}, indent=2))
        return 0

    if args.command == "export":
        exporter = VietnamJobsExporter(db, settings)
        paths = {k: str(v) for k, v in exporter.export_all().items()}
        print(json.dumps(paths, indent=2))
        return 0

    if args.command == "status":
        print(json.dumps(pipeline.get_status(), indent=2))
        return 0

    if args.command == "run-all":
        db.init_db()
        seed_res = pipeline.seed_company_directory()
        collect_res = pipeline.collect_sources(source_ids=args.sources, max_pages=args.max_pages)
        enrich_res = pipeline.enrich_companies(limit=args.enrich_limit)
        archived = pipeline.archive_expired()
        exporter = VietnamJobsExporter(db, settings)
        export_paths = {k: str(v) for k, v in exporter.export_all().items()}
        print(
            json.dumps(
                {
                    "seed": seed_res,
                    "collect": collect_res,
                    "enrich": enrich_res,
                    "archived_expired": archived,
                    "exports": export_paths,
                    "status": pipeline.get_status(),
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
