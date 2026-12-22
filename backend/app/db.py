"""SQLAlchemy 引擎、Session 与建表。"""
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


def make_engine(url: str):
    kwargs = {}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    return create_engine(url, **kwargs)


engine = make_engine(settings.database_url)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def _migrate(engine) -> None:
    """轻量迁移：给已存在的旧表补齐新增的扩展列（不删数据，幂等）。"""
    from sqlalchemy import inspect, text
    insp = inspect(engine)
    tables = set(insp.get_table_names())
    with engine.begin() as conn:
        if 'users' in tables and 'expires_at' not in {c['name'] for c in insp.get_columns('users')}:
            conn.execute(text('ALTER TABLE users ADD COLUMN expires_at INTEGER'))
        if 'team_members' in tables:
            existing = {c['name'] for c in insp.get_columns('team_members')}
            if 'competition_id' not in existing:
                conn.execute(text('ALTER TABLE team_members ADD COLUMN competition_id INTEGER'))
                conn.execute(text('UPDATE team_members SET competition_id = (SELECT competition_id FROM teams WHERE teams.id = team_members.team_id)'))
            conn.execute(text('CREATE UNIQUE INDEX IF NOT EXISTS uk_team_members_comp_user ON team_members (competition_id, user_id)'))
        if 'competitions' in tables:
            existing = {c['name'] for c in insp.get_columns('competitions')}
            if 'team_mode' not in existing:
                conn.execute(text("ALTER TABLE competitions ADD COLUMN team_mode VARCHAR(16) NOT NULL DEFAULT 'team'"))
            if 'dark_mode_ledger_id' not in existing:
                conn.execute(text('ALTER TABLE competitions ADD COLUMN dark_mode_ledger_id INTEGER'))
            if 'timeout_minutes' not in existing:
                conn.execute(text('ALTER TABLE competitions ADD COLUMN timeout_minutes INTEGER NOT NULL DEFAULT 0'))
            if 'timeout_rate' not in existing:
                conn.execute(text('ALTER TABLE competitions ADD COLUMN timeout_rate FLOAT NOT NULL DEFAULT 0.5'))
            if 'team_size' not in existing:
                conn.execute(text('ALTER TABLE competitions ADD COLUMN team_size INTEGER NOT NULL DEFAULT 3'))


def init_db() -> None:
    """按模型建全部表，并给旧库补齐缺失的列（幂等）。"""
    from app import models  # noqa: F401  确保所有模型注册到 Base.metadata
    Base.metadata.create_all(engine)
    _migrate(engine)
