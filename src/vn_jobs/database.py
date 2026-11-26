"""SQLAlchemy engine management (PostgreSQL primary + optional SQLite fallback) and initialization."""

from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Iterator, Optional

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from vn_jobs.config import PORTAL_CATALOG, Settings
from vn_jobs.models import Base, Province, Source
from vn_jobs.provinces import PROVINCES_63_TO_34

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages SQLAlchemy engine, sessions, seeding, and backend fallback."""

    def __init__(self, settings: Optional[Settings] = None, database_url: Optional[str] = None) -> None:
        self.settings = settings or Settings()
        self.requested_url = database_url or self.settings.database_url
        self.active_url = self.requested_url
        self.backend_name = "postgresql" if self.requested_url.startswith("postgresql") else "sqlite"
        self.engine = self._create_resilient_engine(self.requested_url)
        self.SessionLocal = sessionmaker(bind=self.engine, autoflush=False, autocommit=False, expire_on_commit=False)

    def _create_resilient_engine(self, url: str) -> Engine:
        if url.startswith("postgresql"):
            try:
                pg_engine = create_engine(
                    url,
                    pool_pre_ping=True,
                    pool_size=5,
                    max_overflow=10,
                    connect_args={"connect_timeout": 2},
                )
                with pg_engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                self.backend_name = "postgresql"
                self.active_url = url
                return pg_engine
            except Exception as exc:
                if not self.settings.allow_sqlite_fallback:
                    raise
                logger.warning(
                    "PostgreSQL unreachable (%s). Falling back to SQLite at %s",
                    exc,
                    self.settings.sqlite_fallback_path,
                )
                url = f"sqlite:///{self.settings.sqlite_fallback_path.as_posix()}"

        self.backend_name = "sqlite"
        self.active_url = url
        sqlite_engine = create_engine(url, connect_args={"check_same_thread": False, "timeout": 30})

        @event.listens_for(sqlite_engine, "connect")
        def _set_sqlite_pragmas(dbapi_conn, _connection_record):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL;")
            cur.execute("PRAGMA foreign_keys=ON;")
            cur.execute("PRAGMA synchronous=NORMAL;")
            cur.close()

        return sqlite_engine

    @contextmanager
    def session(self) -> Iterator[Session]:
        sess = self.SessionLocal()
        try:
            yield sess
            sess.commit()
        except Exception:
            sess.rollback()
            raise
        finally:
            sess.close()

    def init_db(self) -> None:
        """Create all tables and seed 63 historical provinces -> 34 current units + 29 sources."""
        Base.metadata.create_all(self.engine)
        with self.session() as sess:
            existing_provs = {row[0] for row in sess.query(Province.historical_code).all()}
            for rec in PROVINCES_63_TO_34:
                if rec.historical_code not in existing_provs:
                    sess.add(
                        Province(
                            historical_code=rec.historical_code,
                            historical_name_vi=rec.historical_name_vi,
                            historical_name_en=rec.historical_name_en,
                            current_code=rec.current_code,
                            current_name_vi=rec.current_name_vi,
                            current_name_en=rec.current_name_en,
                            region=rec.region,
                            slug=rec.slug,
                            is_merged=rec.is_merged,
                            merge_note=rec.merge_note,
                        )
                    )

            existing_sources = {row[0] for row in sess.query(Source.source_id).all()}
            for src in PORTAL_CATALOG:
                if src.source_id not in existing_sources:
                    sess.add(
                        Source(
                            source_id=src.source_id,
                            name=src.name,
                            base_url=src.base_url,
                            portal_type=src.portal_type,
                            access_method=src.access_method,
                            rate_limit_rpm=src.rate_limit_rpm,
                            enabled=src.enabled_by_default,
                            notes=src.notes,
                        )
                    )
        logger.info("Initialized database (%s): %s", self.backend_name, self.active_url)
