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
