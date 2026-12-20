"""角色管理：权限列表、角色查看/新建/删除。"""
from fastapi.testclient import TestClient


def _login(app, username, password):
    c = TestClient(app)
    r = c.post('/api/auth/login', json={'username': username, 'password': password})
    assert r.status_code == 200, r.text
    return c


def test_list_permissions_and_roles(seeded_app):
    admin = _login(seeded_app, 'admin', 'admin12345')
    perms = admin.get('/api/permissions').json()['data']
    codes = {p['code'] for p in perms}
    assert {'user:manage', 'role:manage', 'contest:manage', 'audit:view'} <= codes

    roles = admin.get('/api/roles').json()['data']
    assert {'admin', 'player'} <= {r['code'] for r in roles}


def test_create_and_delete_custom_role(seeded_app):
    admin = _login(seeded_app, 'admin', 'admin12345')
    perms = admin.get('/api/permissions').json()['data']
    pid = next(p['id'] for p in perms if p['code'] == 'user:manage')

    r = admin.post('/api/roles', json={'code': 'acct_admin', 'name': '账号管理员', 'permission_ids': [pid]})
    assert r.status_code == 200 and r.json()['code'] == 0
    rid = r.json()['data']['id']

    admin_id = next(x['id'] for x in admin.get('/api/roles').json()['data'] if x['code'] == 'admin')
    player_id = next(x['id'] for x in admin.get('/api/roles').json()['data'] if x['code'] == 'player')
    assert admin.delete(f'/api/roles/{admin_id}').status_code == 409
    assert admin.delete(f'/api/roles/{player_id}').status_code == 409
    assert admin.delete(f'/api/roles/{rid}').status_code == 200


def test_player_cannot_create_role(seeded_app):
    player = _login(seeded_app, 'player_A', 'player123')
    r = player.post('/api/roles', json={'code': 'x', 'name': 'x', 'permission_ids': []})
    assert r.status_code == 403
