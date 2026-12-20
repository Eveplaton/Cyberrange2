"""pytest 共享夹具：在导入 app 前固定测试环境变量与临时 SQLite 库。"""
import os
import tempfile

import pytest

# 必须在导入 app.* 之前设置，config 在模块加载时读取环境变量
_tmpdir = tempfile.mkdtemp(prefix='cyber-range-test-')
os.environ['SESSION_KEY'] = 'test-session-key-0123456789abcdef0123456789abcdef'
os.environ['DATABASE_URL'] = 'sqlite:///' + os.path.join(_tmpdir, 'test.db')
os.environ['PROVIDER'] = 'fake'
os.environ['UPLOAD_DIR'] = os.path.join(_tmpdir, 'uploads')


@pytest.fixture()
def db_session():
    """一个已建好全部表、可回滚的 Session；测试间互相隔离。"""
    from app.db import Base, SessionLocal, engine

    Base.metadata.create_all(engine)
    session = SessionLocal()
    yield session
    session.rollback()
    session.close()


@pytest.fixture()
def client():
    """一个全新的 FastAPI 应用 + TestClient（空库起步，测试间隔离）。"""
    from app.db import Base, engine
    from app.main import create_app
    from fastapi.testclient import TestClient

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    app = create_app()
    with TestClient(app) as c:
        yield c
