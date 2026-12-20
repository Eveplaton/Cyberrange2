"""公告：管理员 CRUD、选手可见。"""
from fastapi.testclient import TestClient


def _login(app, username, password):
    c = TestClient(app)
    r = c.post('/api/auth/login', json={'username': username, 'password': password})
    assert r.status_code == 200, r.text
    return c


def _contest(data, title):
    return next(c for c in data if c['title'] == title)


def test_admin_crud_announcement(full_app):
    admin = _login(full_app, 'admin', 'admin12345')
    cid = _contest(admin.get('/api/contests').json()['data'], '校赛')['id']
    r = admin.post(f'/api/contests/{cid}/announcements', json={'title': '通知', 'content': '内容'})
    assert r.status_code == 200
    aid = r.json()['data']['id']
    assert admin.patch(f'/api/contests/{cid}/announcements/{aid}', json={'title': '通知2'}).status_code == 200
    assert admin.delete(f'/api/contests/{cid}/announcements/{aid}').status_code == 200


def test_player_sees_but_cannot_create(full_app):
    app = full_app
    pa = _login(app, 'player_A', 'player123')
    cid = _contest(pa.get('/api/contests').json()['data'], '校赛')['id']
    assert len(pa.get(f'/api/contests/{cid}/announcements').json()['data']) >= 1  # seed 有 1 条
    assert pa.post(f'/api/contests/{cid}/announcements', json={'title': 'x', 'content': 'y'}).status_code == 403
