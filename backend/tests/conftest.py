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


def _seed_rbac_base():
    """测试用 RBAC 底座：全平台权限 + admin/player 角色 + admin/player_A/player_B 账号。"""
    from sqlalchemy import select

    from app.db import SessionLocal
    from app.models import Role, User, UserRole
    from app.rbac import ensure_admin_permissions, ensure_global_permissions
    from app.security import hash_password

    with SessionLocal() as db:
        ensure_global_permissions(db)
        admin = db.scalar(select(Role).where(Role.code == 'admin'))
        if admin is None:
            admin = Role(code='admin', name='管理员')
            db.add(admin)
            db.flush()
        player = db.scalar(select(Role).where(Role.code == 'player'))
        if player is None:
            player = Role(code='player', name='选手')
            db.add(player)
            db.flush()
        ensure_admin_permissions(db)
        accounts = [('admin', admin, 'admin12345'), ('player_A', player, 'player123'), ('player_B', player, 'player123')]
        for username, role, pwd in accounts:
            user = db.scalar(select(User).where(User.username == username))
            if user is None:
                user = User(username=username, password_hash=hash_password(pwd))
                db.add(user)
                db.flush()
            if db.get(UserRole, (user.id, role.id, 0)) is None:
                db.add(UserRole(user_id=user.id, role_id=role.id, competition_id=0))
        db.commit()


@pytest.fixture()
def seeded_app():
    """空库 + RBAC 底座的 FastAPI 应用（不返回 client，测试自行建 TestClient 登录不同账号）。"""
    from app.db import Base, engine
    from app.main import create_app

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    _seed_rbac_base()
    return create_app()


@pytest.fixture()
def full_app():
    """空库 + 完整 seed（含赛事/队伍/题目）的 FastAPI 应用。"""
    from app.db import Base, engine
    from app.main import create_app
    from app.seed import seed

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    seed()
    return create_app()
