"""动态实例（fake 提供器）与跨队 flag 反作弊。"""
from sqlalchemy import select
from fastapi.testclient import TestClient

from app.config import settings
from app.models import Challenge, CheatLog, Instance, Team
from app.security import decrypt_flag


def _login(app, username, password):
    c = TestClient(app)
    r = c.post('/api/auth/login', json={'username': username, 'password': password})
    assert r.status_code == 200, r.text
    return c


def _contest(data, title):
    return next(c for c in data if c['title'] == title)


def _dyn_challenge(client):
    cid = _contest(client.get('/api/contests').json()['data'], '校赛')['id']
    chs = client.get(f'/api/contests/{cid}/challenges').json()['data']
    dyn = next(c for c in chs if c['title'] == 'Web 动态靶标')
    return cid, dyn


def test_start_query_stop_reset(full_app):
    app = full_app
    pa = _login(app, 'player_B', 'player123')
    cid, dyn = _dyn_challenge(pa)

    r = pa.post(f'/api/contests/{cid}/challenges/{dyn["id"]}/instances')
    assert r.status_code == 200
    assert r.json()['data']['status'] == 'running'
    assert r.json()['data']['access_url']

    me = pa.get(f'/api/contests/{cid}/challenges/{dyn["id"]}/instance').json()['data']
    assert me['status'] == 'running'

    # 每队每题最多 1 个运行中实例
    assert pa.post(f'/api/contests/{cid}/challenges/{dyn["id"]}/instances').status_code == 409

    assert pa.post(f'/api/contests/{cid}/challenges/{dyn["id"]}/instance/reset').status_code == 200
    assert pa.delete(f'/api/contests/{cid}/challenges/{dyn["id"]}/instance').status_code == 200
    after = pa.get(f'/api/contests/{cid}/challenges/{dyn["id"]}/instance').json()['data']
    assert after['status'] == 'destroyed'


def test_cross_team_instance_403(full_app):
    app = full_app
    pb = _login(app, 'player_B', 'player123')
    cid = _contest(pb.get('/api/contests').json()['data'], '校赛')['id']
    from app.db import SessionLocal
    with SessionLocal() as db:
        team_a = db.scalar(select(Team).where(Team.competition_id == cid, Team.name == 'A队'))
        inst = db.scalar(select(Instance).where(Instance.team_id == team_a.id))
    assert pb.get(f'/api/contests/{cid}/instances/{inst.id}').status_code == 403


def test_cross_team_flag_cheat_log(full_app):
    app = full_app
    from app.db import SessionLocal
    with SessionLocal() as db:
        team_a = db.scalar(select(Team).where(Team.name == 'A队'))
        cid = team_a.competition_id
        team_b = db.scalar(select(Team).where(Team.competition_id == cid, Team.name == 'B队'))
        dyn = db.scalar(select(Challenge).where(Challenge.competition_id == cid, Challenge.is_dynamic == 1))
        inst_a = db.scalar(select(Instance).where(Instance.team_id == team_a.id, Instance.challenge_id == dyn.id))
        a_flag = decrypt_flag(inst_a.dynamic_flag, dyn.id, settings.session_key)
        dyn_id = dyn.id
        team_b_id = team_b.id
        team_a_id = team_a.id

    pb = _login(app, 'player_B', 'player123')
    r = pb.post(f'/api/contests/{cid}/challenges/{dyn_id}/submit', json={'flag': a_flag})
    assert r.json()['data']['verdict'] != 'correct'

    from app.db import SessionLocal
    with SessionLocal() as db:
        cheat = db.query(CheatLog).filter(CheatLog.cheat_type == 'cross_team_flag').all()
        assert len(cheat) >= 1
        assert cheat[0].submitter_team_id == team_b_id
        assert cheat[0].owner_team_id == team_a_id


def test_reset_all_instances(full_app):
    app = full_app
    admin = _login(app, 'admin', 'admin12345')
    cid = _contest(admin.get('/api/contests').json()['data'], '校赛')['id']

    from app.db import SessionLocal
    with SessionLocal() as db:
        before_flag = db.scalar(select(Instance).where(
            Instance.competition_id == cid, Instance.status == 'running')).dynamic_flag

    r = admin.post(f'/api/contests/{cid}/instances/reset')
    assert r.status_code == 200
    assert r.json()['data']['count'] >= 1

    with SessionLocal() as db:
        after_flag = db.scalar(select(Instance).where(
            Instance.competition_id == cid, Instance.status == 'running')).dynamic_flag
    assert before_flag != after_flag  # 动态 flag 已重新签发


def test_reset_all_instances_requires_manager(full_app):
    app = full_app
    pa = _login(app, 'player_A', 'player123')
    cid = _contest(pa.get('/api/contests').json()['data'], '校赛')['id']
    assert pa.post(f'/api/contests/{cid}/instances/reset').status_code == 403
