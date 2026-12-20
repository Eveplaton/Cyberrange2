"""跨角色越权：普通选手 Token 调管理员高危接口 → 403 且落审计。"""
from fastapi.testclient import TestClient

from app.models import AuditLog


def _login(app, username, password):
    c = TestClient(app)
    r = c.post('/api/auth/login', json={'username': username, 'password': password})
    assert r.status_code == 200, r.text
    return c


def test_cross_role_403_and_audit(seeded_app):
    app = seeded_app
    player = _login(app, 'player_A', 'player123')

    assert player.post('/api/roles', json={'code': 'x', 'name': 'x', 'permission_ids': []}).status_code == 403
    assert player.patch('/api/users/999/status', json={'status': 'ban'}).status_code == 403
    assert player.delete('/api/users/999').status_code == 403

    from app.db import SessionLocal
    with SessionLocal() as db:
        denied = db.query(AuditLog).filter(AuditLog.result_code == 'denied').count()
        assert denied >= 3
        # 日志不含明文密码/敏感信息
        for log in db.query(AuditLog).filter(AuditLog.result_code == 'denied').all():
            blob = (log.before_snapshot or '') + (log.after_snapshot or '')
            assert 'password' not in blob.lower()
            assert 'admin12345' not in blob
