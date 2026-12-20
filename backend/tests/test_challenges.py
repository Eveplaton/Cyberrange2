"""题目、附件、提交判题与排行榜。"""
from fastapi.testclient import TestClient


def _login(app, username, password):
    c = TestClient(app)
    r = c.post('/api/auth/login', json={'username': username, 'password': password})
    assert r.status_code == 200, r.text
    return c


def _contest(data, title):
    return next(c for c in data if c['title'] == title)


def test_list_published_for_all_roles(full_app):
    app = full_app
    admin = _login(app, 'admin', 'admin12345')
    cid = _contest(admin.get('/api/contests').json()['data'], '校赛')['id']
    assert len(admin.get(f'/api/contests/{cid}/challenges').json()['data']) == 4

    pa = _login(app, 'player_A', 'player123')
    chs = pa.get(f'/api/contests/{cid}/challenges').json()['data']
    assert len(chs) == 4
    # 已解出的题带 solved 标记
    web = next(c for c in chs if c['title'] == 'Web 签到')
    assert web['solved'] is True


def test_create_edit_delete_challenge(full_app):
    app = full_app
    admin = _login(app, 'admin', 'admin12345')
    cid = _contest(admin.get('/api/contests').json()['data'], '校赛')['id']

    r = admin.post(f'/api/contests/{cid}/challenges', json={
        'title': '新题', 'category': 'web', 'difficulty': 'easy',
        'description': 'x', 'initial_score': 500, 'decay_step': 20,
        'static_flag': 'flag{new}', 'flag_check_mode': 'EXACT'})
    assert r.status_code == 200
    ch_id = r.json()['data']['id']

    assert admin.patch(f'/api/contests/{cid}/challenges/{ch_id}', json={'title': '新题2'}).status_code == 200
    assert admin.delete(f'/api/contests/{cid}/challenges/{ch_id}').status_code == 200
    assert all(c['id'] != ch_id for c in admin.get(f'/api/contests/{cid}/challenges').json()['data'])


def test_submit_verdicts(full_app):
    app = full_app
    pa = _login(app, 'player_A', 'player123')
    cid = _contest(pa.get('/api/contests').json()['data'], '校赛')['id']
    chs = pa.get(f'/api/contests/{cid}/challenges').json()['data']
    web = next(c for c in chs if c['title'] == 'Web 签到')
    crypto = next(c for c in chs if c['title'] == '古典密码')

    r = pa.post(f'/api/contests/{cid}/challenges/{web["id"]}/submit', json={'flag': 'flag{web_signin}'})
    assert r.json()['data']['verdict'] == 'already_solved'

    r2 = pa.post(f'/api/contests/{cid}/challenges/{crypto["id"]}/submit', json={'flag': 'flag{wrong}'})
    assert r2.json()['data']['verdict'] == 'incorrect'

    r3 = pa.post(f'/api/contests/{cid}/challenges/{crypto["id"]}/submit', json={'flag': 'flag{crypto_easy}'})
    assert r3.json()['data']['verdict'] == 'correct'


def test_scoreboard_ranking(full_app):
    admin = _login(full_app, 'admin', 'admin12345')
    cid = _contest(admin.get('/api/contests').json()['data'], '校赛')['id']
    sb = admin.get(f'/api/contests/{cid}/scoreboard').json()['data']['list']
    assert len(sb) >= 1
    # player_A 的 A 队已解 1 题，排第一
    assert sb[0]['team_name'] == 'A队'
    assert sb[0]['solved_count'] >= 1
    assert sb[0]['total_score'] > 0
