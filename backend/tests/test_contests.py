"""赛事：列表/详情、创建/删除、报名、参赛状态。"""
from fastapi.testclient import TestClient


def _login(app, username, password):
    c = TestClient(app)
    r = c.post('/api/auth/login', json={'username': username, 'password': password})
    assert r.status_code == 200, r.text
    return c


def _contest(data, title):
    return next(c for c in data if c['title'] == title)


def test_list_contests_shows_flags(full_app):
    admin = _login(full_app, 'admin', 'admin12345')
    data = admin.get('/api/contests').json()['data']
    xiaosai = _contest(data, '校赛')
    assert xiaosai['can_manage'] is True
    assert xiaosai['status'] == 'running'


def test_create_and_delete_contest(full_app):
    admin = _login(full_app, 'admin', 'admin12345')
    r = admin.post('/api/contests', json={'title': '测试赛', 'start_at': 123, 'end_at': 456})
    assert r.status_code == 200
    cid = r.json()['data']['id']

    perms = admin.get('/api/permissions').json()['data']
    assert any(p['code'] == f'competition:manage:{cid}' for p in perms)

    assert admin.delete(f'/api/contests/{cid}').status_code == 200
    assert all(c['id'] != cid for c in admin.get('/api/contests').json()['data'])


def test_register_and_participation(full_app):
    app = full_app
    TestClient(app).post('/api/auth/register', json={'username': 'newbie', 'password': 'pass12345'})
    nb = _login(app, 'newbie', 'pass12345')
    xinsheng = _contest(nb.get('/api/contests').json()['data'], '新生赛')
    cid = xinsheng['id']

    assert nb.post(f'/api/contests/{cid}/register').status_code == 200
    p = nb.get(f'/api/contests/{cid}/participation').json()['data']
    assert p['registered'] is True
    assert p['status'] == 'active'
    assert nb.post(f'/api/contests/{cid}/register').status_code == 409  # 重复报名
