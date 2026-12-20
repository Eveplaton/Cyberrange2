"""用户管理：列表/搜索、创建、停用启用、重置密码、分配角色、删除。"""
from fastapi.testclient import TestClient


def _login(app, username, password):
    c = TestClient(app)
    r = c.post('/api/auth/login', json={'username': username, 'password': password})
    assert r.status_code == 200, r.text
    return c


def _uid(admin, username):
    lst = admin.get('/api/users', params={'q': username}).json()['data']
    return next(u['id'] for u in lst if u['username'] == username)


def test_create_duplicate_search(seeded_app):
    admin = _login(seeded_app, 'admin', 'admin12345')
    r = admin.post('/api/users', json={'username': 'lin', 'password': 'pass12345'})
    assert r.status_code == 200 and r.json()['code'] == 0
    r2 = admin.post('/api/users', json={'username': 'lin', 'password': 'x'})
    assert r2.json()['code'] == 1001

    found = [u['username'] for u in admin.get('/api/users', params={'q': 'lin'}).json()['data']]
    assert 'lin' in found


def test_ban_reset_and_reenable(seeded_app):
    app = seeded_app
    admin = _login(app, 'admin', 'admin12345')
    admin.post('/api/users', json={'username': 'lin', 'password': 'pass12345'})
    uid = _uid(admin, 'lin')

    lin = _login(app, 'lin', 'pass12345')
    assert lin.get('/api/auth/me').status_code == 200

    # 停用：lin 旧 token 立即失效，且无法再登录
    assert admin.patch(f'/api/users/{uid}/status', json={'status': 'ban'}).status_code == 200
    assert lin.get('/api/auth/me').status_code == 401
    assert TestClient(app).post('/api/auth/login', json={'username': 'lin', 'password': 'pass12345'}).status_code == 401

    # 启用 + 重置密码 → 新密码可登录
    assert admin.post(f'/api/users/{uid}/reset-password', json={'password': 'newpass123'}).status_code == 200
    assert admin.patch(f'/api/users/{uid}/status', json={'status': 'active'}).status_code == 200
    assert TestClient(app).post('/api/auth/login', json={'username': 'lin', 'password': 'newpass123'}).status_code == 200


def test_assign_roles_and_delete_user(seeded_app):
    app = seeded_app
    admin = _login(app, 'admin', 'admin12345')
    # 建一个「账号管理员」角色（拥有 user:manage）
    perms = admin.get('/api/permissions').json()['data']
    pid = next(p['id'] for p in perms if p['code'] == 'user:manage')
    role = admin.post('/api/roles', json={'code': 'acct_admin', 'name': '账号管理员', 'permission_ids': [pid]}).json()['data']
    role_id = role['id']

    admin.post('/api/users', json={'username': 'office', 'password': 'pass12345'})
    uid = _uid(admin, 'office')
    assert admin.put(f'/api/users/{uid}/roles', json={'role_ids': [role_id]}).status_code == 200

    # office 现在拥有 user:manage
    office = _login(app, 'office', 'pass12345')
    me = office.get('/api/auth/me').json()['data']
    assert 'user:manage' in me['permissions']

    # 删除无关联记录的用户
    admin.post('/api/users', json={'username': 'tmp', 'password': 'pass12345'})
    tmp_id = _uid(admin, 'tmp')
    assert admin.delete(f'/api/users/{tmp_id}').status_code == 200
    assert not any(u['username'] == 'tmp' for u in admin.get('/api/users').json()['data'])
