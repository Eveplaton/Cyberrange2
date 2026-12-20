"""审计接口：GET /api/audit-logs。"""
from fastapi.testclient import TestClient


def _login(app, username, password):
    c = TestClient(app)
    r = c.post('/api/auth/login', json={'username': username, 'password': password})
    assert r.status_code == 200, r.text
    return c


def test_audit_logs_endpoint_returns_list(seeded_app):
    admin = _login(seeded_app, 'admin', 'admin12345')
    r = admin.get('/api/audit-logs?limit=100')
    assert r.status_code == 200, r.text
    assert r.json()['code'] == 0
    assert isinstance(r.json()['data'], list)


def test_audit_logs_requires_audit_view(seeded_app):
    player = _login(seeded_app, 'player_A', 'player123')
    assert player.get('/api/audit-logs').status_code == 403
