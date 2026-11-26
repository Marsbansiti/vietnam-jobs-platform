"""Main incremental collection, checkpointing, enrichment, and archival pipeline."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from vn_jobs.config import PORTAL_CATALOG, SEARCH_QUERIES_BILINGUAL, Settings
from vn_jobs.connectors import build_connector_registry
from vn_jobs.connectors.company_careers import load_local_vietnam_company_seeds
from vn_jobs.database import DatabaseManager
from vn_jobs.deduplication import archive_expired_active_jobs, upsert_company, upsert_job
from vn_jobs.http_client import RateLimitedHttpClient
from vn_jobs.linkedin_research import CompanyIntelligenceEnricher
from vn_jobs.models import (
    CollectionCheckpoint,
    Company,
    HistoricalJob,
    Job,
    Source,
    SourceCollectionLog,
)

logger = logging.getLogger(__name__)


def build_default_queries() -> List[str]:
    """Return bilingual Vietnamese + English search queries covering target domains."""
    queries: List[str] = []
    for en_q, vi_q in SEARCH_QUERIES_BILINGUAL:
        queries.append(vi_q)
        queries.append(en_q)
    return queries


class VietnamJobsPipeline:
    """Coordinates resumable multi-portal collection, deduplication, enrichment, and archival."""

    def __init__(self, settings: Optional[Settings] = None, db_manager: Optional[DatabaseManager] = None) -> None:
        self.settings = settings or Settings()
        self.db = db_manager or DatabaseManager(self.settings)

    def seed_company_directory(self) -> Dict[str, int]:
        """Seed known Vietnamese companies (curated employers, YellowPages VN, DoanhNghiep.vn)."""
        seeds = load_local_vietnam_company_seeds()
        inserted = 0
        updated = 0
        with self.db.session() as sess:
            for item in seeds:
                _, created = upsert_company(sess, item)
                if created:
                    inserted += 1
                else:
                    updated += 1
        logger.info("Seeded Vietnam company directory: %s inserted, %s matched/updated", inserted, updated)
        return {"inserted": inserted, "updated": updated, "total_seeds": len(seeds)}

    def collect_sources(
        self,
        *,
        source_ids: Optional[List[str]] = None,
        queries: Optional[List[str]] = None,
        max_pages: int = 3,
        filter_target_roles: bool = True,
        resume_from_checkpoint: bool = True,
    ) -> Dict[str, Any]:
        """Run incremental collection across enabled portals with checkpoints and source logs."""
        run_id = f"run_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        query_list = queries or build_default_queries()
        selected_ids = source_ids or [s.source_id for s in PORTAL_CATALOG if s.enabled_by_default]

        summary: Dict[str, Any] = {
            "run_id": run_id,
            "sources_attempted": 0,
            "jobs_found": 0,
            "jobs_inserted": 0,
            "jobs_updated": 0,
            "duplicates_skipped": 0,
            "archived_expired": 0,
            "per_source": [],
        }

        with RateLimitedHttpClient(
            user_agent=self.settings.user_agent,
            timeout=self.settings.request_timeout,
            min_delay_seconds=self.settings.rate_limit_delay,
            respect_robots_txt=self.settings.respect_robots_txt,
        ) as http_client:
            registry = build_connector_registry(self.settings, http_client)

            for sid in selected_ids:
                connector = registry.get(sid)
                if not connector:
                    continue

                summary["sources_attempted"] += 1
                started_at = datetime.now(timezone.utc)

                start_page = 0 if sid == "vietnamworks" else 1
                checkpoint_key = "default_incremental"
                if resume_from_checkpoint:
                    with self.db.session() as sess:
                        cp = (
                            sess.query(CollectionCheckpoint)
                            .filter(
                                CollectionCheckpoint.source_id == sid,
                                CollectionCheckpoint.checkpoint_key == checkpoint_key,
                            )
                            .first()
                        )
                        if cp and cp.status == "in_progress" and cp.last_page > 0:
                            start_page = cp.last_page

                # High-volume JSON APIs use broader query set; HTML portals use focused bilingual subset
                if sid in ("vietnamworks", "topdev"):
                    # Empty string + key bilingual queries maximize live coverage on fast JSON APIs
                    src_queries = ["", "kế toán", "tài chính", "nhập liệu", "excel", "data analyst", "business analyst", "mis", "báo cáo", "chứng từ", "hành chính", "power bi"]
                else:
                    src_queries = query_list[:8]

                res = connector.collect(
                    src_queries,
                    max_pages=max_pages,
                    start_page=start_page,
                    filter_target_roles=filter_target_roles,
                )

                inserted = updated = dupes = expired = 0
                with self.db.session() as sess:
                    for job_rec in res.jobs:
                        comp_obj, _ = upsert_company(
                            sess,
                            {
                                "company_name": job_rec["company_name"],
                                "official_website": job_rec.get("company_website"),
                                "industry": job_rec.get("company_industry"),
                                "company_description": job_rec.get("company_description"),
                                "company_size": job_rec.get("company_size"),
                                "province_city": job_rec.get("province_city"),
                                "historical_province": job_rec.get("historical_province"),
                                "current_province": job_rec.get("current_province"),
                                "province_code": job_rec.get("province_code"),
                                "official_career_page": job_rec.get("official_company_career_page"),
                                "public_hr_email": job_rec.get("public_hr_email"),
                                "public_recruitment_email": job_rec.get("public_recruitment_email"),
                                "public_careers_email": job_rec.get("public_careers_email"),
                                "source_portal": res.source_name,
                            },
                        )
                        outcome = upsert_job(sess, job_rec, company=comp_obj)
                        if outcome == "inserted":
                            inserted += 1
                        elif outcome == "updated":
                            updated += 1
                        elif outcome == "archived_expired":
                            expired += 1
                        else:
                            dupes += 1

                    # Update checkpoint & source log atomically
                    cp = (
                        sess.query(CollectionCheckpoint)
                        .filter(
                            CollectionCheckpoint.source_id == sid,
                            CollectionCheckpoint.checkpoint_key == checkpoint_key,
                        )
                        .first()
                    )
                    if not cp:
                        cp = CollectionCheckpoint(source_id=sid, checkpoint_key=checkpoint_key)
                        sess.add(cp)
                    cp.last_page = start_page + res.pages_fetched
                    cp.status = "completed" if res.status == "success" else res.status
                    cp.records_collected = (cp.records_collected or 0) + inserted
                    cp.updated_at = datetime.now(timezone.utc)

                    src_row = sess.query(Source).filter(Source.source_id == sid).first()
                    if src_row:
                        src_row.last_collected_at = datetime.now(timezone.utc)
                        if res.status == "blocked":
                            src_row.robots_status = res.error_message or "blocked"

                    sess.add(
                        SourceCollectionLog(
                            run_id=run_id,
                            source_id=sid,
                            source_name=res.source_name,
                            query=f"{len(src_queries)} queries",
                            province="Nationwide (All 63/34 provinces)",
                            status=res.status,
                            pages_fetched=res.pages_fetched,
                            jobs_found=len(res.jobs),
                            jobs_inserted=inserted,
                            jobs_updated=updated,
                            duplicates_skipped=dupes,
                            error_message=res.error_message,
                            started_at=started_at,
                            finished_at=datetime.now(timezone.utc),
                        )
                    )

                summary["jobs_found"] += len(res.jobs)
                summary["jobs_inserted"] += inserted
                summary["jobs_updated"] += updated
                summary["duplicates_skipped"] += dupes
                summary["archived_expired"] += expired
                summary["per_source"].append(
                    {
                        "source_id": sid,
                        "source_name": res.source_name,
                        "status": res.status,
                        "pages_fetched": res.pages_fetched,
                        "jobs_found": len(res.jobs),
                        "inserted": inserted,
                        "updated": updated,
                        "duplicates": dupes,
                        "error": res.error_message,
                    }
                )
                logger.info(
                    "[%s] status=%s pages=%s found=%s inserted=%s updated=%s dupes=%s",
                    res.source_name,
                    res.status,
                    res.pages_fetched,
                    len(res.jobs),
                    inserted,
                    updated,
                    dupes,
                )

        return summary

    def enrich_companies(self, limit: Optional[int] = None) -> Dict[str, int]:
        """Run Section 10 website email discovery, MX check, and LinkedIn company verification."""
        batch_limit = limit or self.settings.max_companies_to_enrich
        with RateLimitedHttpClient(
            user_agent=self.settings.user_agent,
            timeout=self.settings.request_timeout,
            min_delay_seconds=self.settings.rate_limit_delay,
            respect_robots_txt=self.settings.respect_robots_txt,
        ) as http_client:
            enricher = CompanyIntelligenceEnricher(self.settings, http_client)
            with self.db.session() as sess:
                stats = enricher.enrich_companies_batch(sess, limit=batch_limit)
        logger.info("Company enrichment complete: %s", stats)
        return stats

    def archive_expired(self) -> int:
        with self.db.session() as sess:
            count = archive_expired_active_jobs(sess)
        logger.info("Archived %s expired active vacancies into historical_jobs", count)
        return count

    def get_status(self) -> Dict[str, Any]:
        with self.db.session() as sess:
            return {
                "database_backend": self.db.backend_name,
                "active_jobs": sess.query(Job).count(),
                "historical_jobs": sess.query(HistoricalJob).count(),
                "companies": sess.query(Company).count(),
                "sources": sess.query(Source).count(),
                "collection_logs": sess.query(SourceCollectionLog).count(),
            }
