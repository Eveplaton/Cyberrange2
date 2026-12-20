"""导出：成绩 / 答题日志 / WriteUp（CSV）。"""
from fastapi.testclient import TestClient


def _login(app, username, password):
    c = TestClient(app)
    r = c.post('/api/auth/login', json={'username': username, 'password': password})
    assert r.status_code == 200, r.text
    return c


def _contest(data, title):
    return next(c for c in data if c['title'] == title)


def test_export_scoreboard(full_app):
    admin = _login(full_app, 'admin', 'admin12345')
    cid = _contest(admin.get('/api/contests').json()['data'], '校赛')['id']
    r = admin.get(f'/api/contests/{cid}/export/scoreboard')
    assert r.status_code == 200
    assert 'text/csv' in r.headers['content-type']
    assert 'A队' in r.text


def test_export_submissions(full_app):
    admin = _login(full_app, 'admin', 'admin12345')
    cid = _contest(admin.get('/api/contests').json()['data'], '校赛')['id']
    r = admin.get(f'/api/contests/{cid}/export/submissions')
    assert r.status_code == 200
    assert 'Web 签到' in r.text


def test_export_writeups(full_app):
    app = full_app
    admin = _login(app, 'admin', 'admin12345')
    cid = _contest(admin.get('/api/contests').json()['data'], '校赛')['id']

    pa = _login(app, 'player_A', 'player123')
    chs = pa.get(f'/api/contests/{cid}/challenges').json()['data']
    web = next(c for c in chs if c['title'] == 'Web 签到')
    assert pa.post(f'/api/contests/{cid}/challenges/{web["id"]}/writeups',
                   json={'title': '我的WP', 'content': '解法'}).status_code == 200

    r = admin.get(f'/api/contests/{cid}/export/writeups')
    assert r.status_code == 200
    assert '我的WP' in r.text


def test_export_requires_manager(full_app):
    pa = _login(full_app, 'player_A', 'player123')
    cid = _contest(pa.get('/api/contests').json()['data'], '校赛')['id']
    assert pa.get(f'/api/contests/{cid}/export/scoreboard').status_code == 403
