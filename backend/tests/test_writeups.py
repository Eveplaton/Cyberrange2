"""WriteUp：解出后可提交。"""
from fastapi.testclient import TestClient


def _login(app, username, password):
    c = TestClient(app)
    r = c.post('/api/auth/login', json={'username': username, 'password': password})
    assert r.status_code == 200, r.text
    return c


def _contest(data, title):
    return next(c for c in data if c['title'] == title)


def test_writeup_requires_solved(full_app):
    app = full_app
    pa = _login(app, 'player_A', 'player123')
    cid = _contest(pa.get('/api/contests').json()['data'], '校赛')['id']
    chs = pa.get(f'/api/contests/{cid}/challenges').json()['data']
    web = next(c for c in chs if c['title'] == 'Web 签到')
    crypto = next(c for c in chs if c['title'] == '古典密码')

    # 已解出 → 可提交
    r = pa.post(f'/api/contests/{cid}/challenges/{web["id"]}/writeups', json={'title': 'wp', 'content': '解法'})
    assert r.status_code == 200

    # 未解出 → 403
    assert pa.post(f'/api/contests/{cid}/challenges/{crypto["id"]}/writeups',
                   json={'title': 'wp', 'content': 'x'}).status_code == 403

    lst = pa.get(f'/api/contests/{cid}/challenges/{web["id"]}/writeups').json()['data']
    assert len(lst) >= 1
