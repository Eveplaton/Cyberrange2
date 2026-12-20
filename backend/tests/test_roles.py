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


def test_assign_judge_role_to_registered_player_conflict(full_app):
    """把本场裁判角色分给已报名该场的选手 → 409 且原角色保留。"""
    app = full_app
    admin = _login(app, 'admin', 'admin12345')
    xiaosai = next(c for c in admin.get('/api/contests').json()['data'] if c['title'] == '校赛')
    cid = xiaosai['id']
    perms = admin.get('/api/permissions').json()['data']
    judge_perm = next(p['id'] for p in perms if p['code'] == f'competition:manage:{cid}')
    role = admin.post('/api/roles', json={'code': 'school_judge', 'name': '校赛裁判', 'permission_ids': [judge_perm]}).json()['data']

    player_a = next(u for u in admin.get('/api/users', params={'q': 'player_A'}).json()['data'] if u['username'] == 'player_A')
    before = admin.get(f'/api/users/{player_a["id"]}/roles').json()['data']['role_ids']

    r = admin.put(f'/api/users/{player_a["id"]}/roles', json={'role_ids': [role['id']]})
    assert r.status_code == 409
    after = admin.get(f'/api/users/{player_a["id"]}/roles').json()['data']['role_ids']
    assert after == before
    assert role['id'] not in after


def test_assign_judge_role_to_unregistered_user_ok(full_app):
    app = full_app
    admin = _login(app, 'admin', 'admin12345')
    xiaosai = next(c for c in admin.get('/api/contests').json()['data'] if c['title'] == '校赛')
    cid = xiaosai['id']
    perms = admin.get('/api/permissions').json()['data']
    judge_perm = next(p['id'] for p in perms if p['code'] == f'competition:manage:{cid}')
    role = admin.post('/api/roles', json={'code': 'school_judge2', 'name': '校赛裁判2', 'permission_ids': [judge_perm]}).json()['data']

    admin.post('/api/users', json={'username': 'judge1', 'password': 'pass12345'})
    judge = next(u for u in admin.get('/api/users', params={'q': 'judge1'}).json()['data'] if u['username'] == 'judge1')
    r = admin.put(f'/api/users/{judge["id"]}/roles', json={'role_ids': [role['id']]})
    assert r.status_code == 200


def test_assign_roles_invalid_role_rollback(full_app):
    """写入失败（角色不存在）→ 回滚，原角色保留。"""
    app = full_app
    admin = _login(app, 'admin', 'admin12345')
    player_b = next(u for u in admin.get('/api/users', params={'q': 'player_B'}).json()['data'] if u['username'] == 'player_B')
    before = admin.get(f'/api/users/{player_b["id"]}/roles').json()['data']['role_ids']
    r = admin.put(f'/api/users/{player_b["id"]}/roles', json={'role_ids': [999999]})
    assert r.status_code == 400
    after = admin.get(f'/api/users/{player_b["id"]}/roles').json()['data']['role_ids']
    assert after == before
