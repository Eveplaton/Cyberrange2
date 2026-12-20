"""认证：注册 / 登录 / 当前用户 / 退出。"""


def _register(client, username, password='pass12345'):
    return client.post('/api/auth/register', json={'username': username, 'password': password})


def test_register_duplicate_returns_1001(client):
    r = _register(client, 'dup')
    assert r.status_code == 200
    assert r.json()['code'] == 0
    r2 = _register(client, 'dup')
    assert r2.status_code == 200
    assert r2.json()['code'] == 1001


def test_register_missing_field_422(client):
    r = client.post('/api/auth/register', json={'username': 'x'})
    assert r.status_code == 422
    body = r.json()
    assert body['code'] == 422
    assert 'password' in body['message']


def test_login_flow_and_logout_invalidates(client):
    _register(client, 'alice')
    r = client.post('/api/auth/login', json={'username': 'alice', 'password': 'pass12345'})
    assert r.status_code == 200
    data = r.json()['data']
    assert data['user']['username'] == 'alice'
    assert data['token']

    me = client.get('/api/auth/me')
    assert me.status_code == 200
    assert me.json()['data']['username'] == 'alice'

    assert client.post('/api/auth/logout').status_code == 200
    # 退出后 token_version 自增，旧会话立即失效
    assert client.get('/api/auth/me').status_code == 401


def test_login_wrong_password_401(client):
    _register(client, 'bob')
    r = client.post('/api/auth/login', json={'username': 'bob', 'password': 'wrong'})
    assert r.status_code == 401
    assert r.json()['code'] == 401


def test_login_unknown_user_401_same_message(client):
    r = client.post('/api/auth/login', json={'username': 'nobody', 'password': 'x'})
    assert r.status_code == 401
    assert '账号或密码有误' in r.json()['message']


def test_me_requires_auth(client):
    assert client.get('/api/auth/me').status_code == 401
