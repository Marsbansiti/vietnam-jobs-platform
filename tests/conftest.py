"""Shared pytest fixtures using isolated temporary SQLite databases."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vn_jobs.config import Settings
from vn_jobs.database import DatabaseManager


@pytest.fixture
def temp_settings(tmp_path: Path) -> Settings:
    settings = Settings()
    settings.data_dir = tmp_path / "data"
    settings.export_dir = tmp_path / "exports"
    settings.log_dir = tmp_path / "logs"
    settings.sqlite_fallback_path = tmp_path / "data" / "test_vn_jobs.sqlite3"
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.export_dir.mkdir(parents=True, exist_ok=True)
    settings.log_dir.mkdir(parents=True, exist_ok=True)
    settings.enable_mx_verification = False
    return settings


@pytest.fixture
def test_db(temp_settings: Settings) -> DatabaseManager:
    db = DatabaseManager(
        settings=temp_settings,
        database_url=f"sqlite:///{temp_settings.sqlite_fallback_path.as_posix()}",
    )
    db.init_db()
    return db
