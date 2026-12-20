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


def test_list_teams_and_team_status(full_app):
    app = full_app
    admin = _login(app, 'admin', 'admin12345')
    xiaosai = _contest(admin.get('/api/contests').json()['data'], '校赛')
    cid = xiaosai['id']

    teams = admin.get(f'/api/contests/{cid}/teams').json()['data']
    assert len(teams) == 2
    assert {t['name'] for t in teams} == {'A队', 'B队'}
    a = next(t for t in teams if t['name'] == 'A队')
    assert a['number'] == 1
    assert any(m['username'] == 'player_A' and m['member_role'] == 'captain' for m in a['members'])

    # 停用 A 队（team 级）→ 列表状态变为 banned
    assert admin.patch(f'/api/contests/{cid}/teams/{a["id"]}/status', json={'status': 'banned'}).status_code == 200
    teams2 = admin.get(f'/api/contests/{cid}/teams').json()['data']
    assert next(t for t in teams2 if t['id'] == a['id'])['status'] == 'banned'
    # 启用
    assert admin.patch(f'/api/contests/{cid}/teams/{a["id"]}/status', json={'status': 'active'}).status_code == 200


def test_list_teams_requires_manager(full_app):
    app = full_app
    pa = _login(app, 'player_A', 'player123')
    xiaosai = _contest(pa.get('/api/contests').json()['data'], '校赛')
    assert pa.get(f'/api/contests/{xiaosai["id"]}/teams').status_code == 403


def test_update_contest_pause_freeze_timeout(full_app):
    app = full_app
    admin = _login(app, 'admin', 'admin12345')
    xiaosai = _contest(admin.get('/api/contests').json()['data'], '校赛')
    cid = xiaosai['id']

    assert admin.patch(f'/api/contests/{cid}', json={'status': 'paused'}).json()['data']['status'] == 'paused'
    assert admin.patch(f'/api/contests/{cid}', json={'status': 'running'}).json()['data']['status'] == 'running'
    assert admin.patch(f'/api/contests/{cid}', json={'is_dark_mode': 1}).status_code == 200
    assert admin.patch(f'/api/contests/{cid}', json={'timeout_minutes': 30, 'timeout_rate': 0.5}).status_code == 200

    from app.db import SessionLocal
    from app.models import Competition
    with SessionLocal() as db:
        c = db.get(Competition, cid)
        assert c.status == 'running'
        assert c.is_dark_mode == 1
        assert c.dark_mode_time is not None
        assert c.paused_start is not None  # 曾暂停
        assert c.paused_end is not None    # 曾恢复
        assert c.timeout_minutes == 30
        assert c.timeout_rate == 0.5


def test_update_contest_requires_manager(full_app):
    app = full_app
    pa = _login(app, 'player_A', 'player123')
    xiaosai = _contest(pa.get('/api/contests').json()['data'], '校赛')
    assert pa.patch(f'/api/contests/{xiaosai["id"]}', json={'status': 'paused'}).status_code == 403


def test_start_and_end_contest(full_app):
    app = full_app
    admin = _login(app, 'admin', 'admin12345')
    xinsheng = _contest(admin.get('/api/contests').json()['data'], '新生赛')
    assert xinsheng['status'] == 'draft'
    # 开始比赛：draft → running
    r = admin.patch(f'/api/contests/{xinsheng["id"]}', json={'status': 'running'})
    assert r.status_code == 200 and r.json()['data']['status'] == 'running'
    # 结束比赛：running → ended
    r2 = admin.patch(f'/api/contests/{xinsheng["id"]}', json={'status': 'ended'})
    assert r2.status_code == 200 and r2.json()['data']['status'] == 'ended'
