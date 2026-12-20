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


def init_db() -> None:
    """按模型建全部表（幂等）。"""
    from app import models  # noqa: F401  确保所有模型注册到 Base.metadata
    Base.metadata.create_all(engine)
