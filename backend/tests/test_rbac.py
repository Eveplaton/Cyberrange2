"""rbac 权限判定 + 审计落库。"""
import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.audit import _snapshot, write as write_audit
from app.models import AuditLog, Competition, Permission, Role, RolePermission, User, UserRole
from app.rbac import (
    has_competition_permission,
    has_permission,
    require_competition_permission,
    require_permission,
    user_permission_codes,
)


def _mkuser(db, username='u') -> User:
    u = User(username=username, password_hash='x')
    db.add(u)
    db.flush()
    return u


def _grant(db, user: User, *codes: str) -> None:
    """给用户建一个全局角色并绑定给定权限码。"""
    role = Role(code=f'role_{user.username}_{len(codes)}', name='测试角色')
    db.add(role)
    db.flush()
    for code in codes:
        p = db.scalar(select(Permission).where(Permission.code == code))
        if p is None:
            p = Permission(code=code, name=code)
            db.add(p)
            db.flush()
        db.add(RolePermission(role_id=role.id, permission_id=p.id))
    db.add(UserRole(user_id=user.id, role_id=role.id, competition_id=0))
    db.flush()


def test_permission_codes_and_has_permission(db_session):
    db = db_session
    u = _mkuser(db)
    _grant(db, u, 'user:manage')
    assert 'user:manage' in user_permission_codes(db, u.id)
    assert has_permission(db, u.id, 'user:manage')
    assert not has_permission(db, u.id, 'role:manage')


def test_require_permission_denied_writes_audit(db_session):
    db = db_session
    u = _mkuser(db, 'plain')
    with pytest.raises(HTTPException) as exc:
        require_permission(db, u.id, 'user:manage', action='user.create')
    assert exc.value.status_code == 403
    row = db.scalar(select(AuditLog).where(AuditLog.actor_id == u.id))
    assert row is not None
    assert row.result_code == 'denied'
    assert row.action == 'user.create'


def test_require_competition_permission_404_then_403(db_session):
    db = db_session
    u = _mkuser(db, 'noc')
    with pytest.raises(HTTPException) as exc:
        require_competition_permission(db, 999999, u.id)
    assert exc.value.status_code == 404

    c = Competition(title='某比赛', status='draft')
    db.add(c)
    db.flush()
    with pytest.raises(HTTPException) as exc:
        require_competition_permission(db, c.id, u.id, action='contest.manage')
    assert exc.value.status_code == 403
    assert has_competition_permission(db, c.id, u.id) is False


def test_has_competition_permission_with_scoped_code(db_session):
    db = db_session
    c = Competition(title='某比赛', status='draft')
    db.add(c)
    db.flush()
    u = _mkuser(db, 'judge')
    _grant(db, u, f'competition:manage:{c.id}')
    assert has_competition_permission(db, c.id, u.id) is True


def test_audit_snapshot_serializes_and_truncates(db_session):
    db = db_session
    u = _mkuser(db, 'a')
    write_audit(db, actor_id=u.id, action='user.login', result='success', target='u:a',
                before={'username': 'a', 'extra': 'x' * 5000})
    db.commit()
    row = db.scalar(select(AuditLog).where(AuditLog.actor_id == u.id))
    assert row is not None
    assert row.result_code == 'success'
    assert len(row.before_snapshot or '') <= 2000
    assert _snapshot({'a': 1}) == '{"a": 1}'
    assert _snapshot(None) is None
