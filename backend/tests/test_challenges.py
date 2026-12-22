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


def test_create_dynamic_challenge_and_submit(full_app):
    app = full_app
    admin = _login(app, 'admin', 'admin12345')
    cid = _contest(admin.get('/api/contests').json()['data'], '校赛')['id']
    r = admin.post(f'/api/contests/{cid}/challenges', json={
        'title': '新动态题', 'category': 'web', 'difficulty': 'medium',
        'description': 'dyn', 'initial_score': 900, 'decay_step': 30,
        'is_dynamic': 1, 'docker_image': 'ubuntu:22.04', 'flag_env_name': 'FLAG', 'container_port': 8080,
    })
    assert r.status_code == 200, r.text
    ch_id = r.json()['data']['id']

    from sqlalchemy import select
    from app.db import SessionLocal
    from app.models import Challenge, ChallengeImage, ChallengeImagePort
    with SessionLocal() as db:
        c = db.get(Challenge, ch_id)
        assert c.is_dynamic == 1 and c.static_flag is None
        img = db.scalar(select(ChallengeImage).where(ChallengeImage.challenge_id == ch_id))
        assert img is not None and img.docker_image == 'ubuntu:22.04' and img.flag_env_name == 'FLAG'
        port = db.scalar(select(ChallengeImagePort).where(ChallengeImagePort.image_id == img.id))
        assert port is not None and port.container_port == 8080

    # 发布后选手可启动实例并提交正确 flag
    assert admin.patch(f'/api/contests/{cid}/challenges/{ch_id}', json={'is_published': 1}).status_code == 200
    pa = _login(app, 'player_A', 'player123')
    inst = pa.post(f'/api/contests/{cid}/challenges/{ch_id}/instances')
    assert inst.status_code == 200, inst.text
    data = inst.json()['data']
    assert data['status'] == 'running' and data['access_url']
    r2 = pa.post(f'/api/contests/{cid}/challenges/{ch_id}/submit', json={'flag': data['dynamic_flag']})
    assert r2.json()['data']['verdict'] == 'correct'


def test_scoreboard_freeze(full_app):
    app = full_app
    admin = _login(app, 'admin', 'admin12345')
    cid = _contest(admin.get('/api/contests').json()['data'], '校赛')['id']

    def a_score():
        lst = admin.get(f'/api/contests/{cid}/scoreboard').json()['data']['list']
        return next(r for r in lst if r['team_name'] == 'A队')['total_score']

    before = a_score()
    assert admin.patch(f'/api/contests/{cid}', json={'is_dark_mode': 1}).status_code == 200

    # 冻结期间 A 队再解一题
    pa = _login(app, 'player_A', 'player123')
    chs = pa.get(f'/api/contests/{cid}/challenges').json()['data']
    crypto = next(c for c in chs if c['title'] == '古典密码')
    assert pa.post(f'/api/contests/{cid}/challenges/{crypto["id"]}/submit', json={'flag': 'flag{crypto_easy}'}).json()['data']['verdict'] == 'correct'

    # 冻结中榜单分数不变
    assert a_score() == before
    # 解冻后恢复实时
    assert admin.patch(f'/api/contests/{cid}', json={'is_dark_mode': 0}).status_code == 200
    assert a_score() > before


def test_timeout_penalty(full_app):
    app = full_app
    admin = _login(app, 'admin', 'admin12345')
    cid = _contest(admin.get('/api/contests').json()['data'], '校赛')['id']
    # 开赛 30 分钟后提交得分减半
    admin.patch(f'/api/contests/{cid}', json={'timeout_minutes': 30, 'timeout_rate': 0.5})

    pa = _login(app, 'player_A', 'player123')
    chs = pa.get(f'/api/contests/{cid}/challenges').json()['data']
    crypto = next(c for c in chs if c['title'] == '古典密码')
    r = pa.post(f'/api/contests/{cid}/challenges/{crypto["id"]}/submit', json={'flag': 'flag{crypto_easy}'})
    d = r.json()['data']
    assert d['verdict'] == 'correct'
    # 校赛已开赛约 1 小时（seed），> 30 分钟 → 800 分减半 = 400
    assert d['points'] == 400.0
