"""应用工厂与 server 入口：启动即 seed。"""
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
