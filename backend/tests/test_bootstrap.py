"""应用工厂与 server 入口：启动即 seed。"""
import pytest
from sqlalchemy import select

from app.models import User


def test_server_factory_seeds():
    from app.db import Base, SessionLocal, engine
    from app.server import factory

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    factory()  # 应幂等 seed

    with SessionLocal() as db:
        assert db.scalar(select(User).where(User.username == 'admin')) is not None
        assert db.scalar(select(User).where(User.username == 'player_A')) is not None


def test_create_app_requires_session_key(monkeypatch):
    from app import config
    from app.main import create_app

    monkeypatch.setattr(config.settings, 'session_key', '')
    with pytest.raises(RuntimeError):
        create_app()


def test_migrate_adds_missing_columns(tmp_path):
    from sqlalchemy import inspect, text

    from app.db import _migrate, make_engine

    e = make_engine('sqlite:///' + str(tmp_path / 'old.db'))
    with e.begin() as conn:
        conn.execute(text('CREATE TABLE users (id INTEGER PRIMARY KEY, username VARCHAR(64))'))
        conn.execute(text('CREATE TABLE competitions (id INTEGER PRIMARY KEY, title VARCHAR(128))'))
    _migrate(e)
    insp = inspect(e)
    assert 'expires_at' in {c['name'] for c in insp.get_columns('users')}
    assert {'team_mode', 'dark_mode_ledger_id', 'timeout_minutes', 'timeout_rate'} <= {c['name'] for c in insp.get_columns('competitions')}


def test_schema_sql_creates_all_tables(tmp_path):
    """从零执行 01_schema.sql → 23 张表齐全（含关联表）。"""
    import sqlite3
    from pathlib import Path

    from app import models  # noqa: F401
    from app.db import Base

    sql = Path(__file__).resolve().parents[1].joinpath('sql', '01_schema.sql').read_text(encoding='utf-8')
    conn = sqlite3.connect(tmp_path / 'schema.db')
    conn.executescript(sql)
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert len(Base.metadata.tables) == 23
    assert set(Base.metadata.tables.keys()) <= tables
    conn.close()
