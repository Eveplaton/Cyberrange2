"""赛事级权限：本场管理员不能报名、本场裁判只能管本场名单。"""
from fastapi.testclient import TestClient


def _login(app, username, password):
    c = TestClient(app)
    r = c.post('/api/auth/login', json={'username': username, 'password': password})
    assert r.status_code == 200, r.text
    return c


def _contest(data, title):
    return next(c for c in data if c['title'] == title)


def test_contest_manager_cannot_register(full_app):
    admin = _login(full_app, 'admin', 'admin12345')
    xinsheng = _contest(admin.get('/api/contests').json()['data'], '新生赛')
    r = admin.post(f'/api/contests/{xinsheng["id"]}/register')
    assert r.status_code == 409


def test_scoped_manager_only_manages_own_contest(full_app):
    app = full_app
    admin = _login(app, 'admin', 'admin12345')
    xinsheng = _contest(admin.get('/api/contests').json()['data'], '新生赛')
    xiaosai = _contest(admin.get('/api/contests').json()['data'], '校赛')

    # 建「新生赛裁判」角色（仅新生赛管理权限），分配给 player_A
    perms = admin.get('/api/permissions').json()['data']
    pid = next(p['id'] for p in perms if p['code'] == f'competition:manage:{xinsheng["id"]}')
    role = admin.post('/api/roles', json={'code': 'judge', 'name': '新生赛裁判', 'permission_ids': [pid]}).json()['data']
    users = admin.get('/api/users', params={'q': 'player_A'}).json()['data']
    player_a_id = next(u['id'] for u in users if u['username'] == 'player_A')
    admin.put(f'/api/users/{player_a_id}/roles', json={'role_ids': [role['id']]})

    pa = _login(app, 'player_A', 'player123')
    # 能管新生赛名单
    assert pa.get(f'/api/contests/{xinsheng["id"]}/participants').status_code == 200
    # 不能管校赛名单
    assert pa.get(f'/api/contests/{xiaosai["id"]}/participants').status_code == 403
