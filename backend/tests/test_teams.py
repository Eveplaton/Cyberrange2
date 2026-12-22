"""组队：建队/邀请码/加入/退出 + 跨队伍越权。"""
from sqlalchemy import select
from fastapi.testclient import TestClient

from app.models import AuditLog, Submission, Team


def _login(app, username, password):
    c = TestClient(app)
    r = c.post('/api/auth/login', json={'username': username, 'password': password})
    assert r.status_code == 200, r.text
    return c


def _contest(data, title):
    return next(c for c in data if c['title'] == title)


def test_create_team_invite_join(full_app):
    app = full_app
    TestClient(app).post('/api/auth/register', json={'username': 'cap', 'password': 'pass12345'})
    TestClient(app).post('/api/auth/register', json={'username': 'mem', 'password': 'pass12345'})
    cap = _login(app, 'cap', 'pass12345')
    xinsheng = _contest(cap.get('/api/contests').json()['data'], '校赛')
    cid = xinsheng['id']
    cap.post(f'/api/contests/{cid}/register')

    team = cap.post(f'/api/contests/{cid}/teams', json={'name': '超级队'}).json()['data']
    tid = team['id']
    # 队名同场唯一：另一用户再建同名队 → 1001
    TestClient(app).post('/api/auth/register', json={'username': 'cap3', 'password': 'pass12345'})
    cap3 = _login(app, 'cap3', 'pass12345')
    cap3.post(f'/api/contests/{cid}/register')
    assert cap3.post(f'/api/contests/{cid}/teams', json={'name': '超级队'}).json()['code'] == 1001

    code = cap.post(f'/api/contests/{cid}/teams/{tid}/invites').json()['data']['codes'][0]['code']

    mem = _login(app, 'mem', 'pass12345')
    assert mem.post(f'/api/contests/{cid}/join', json={'code': code}).status_code == 200


def test_join_reused_code_409(full_app):
    app = full_app
    TestClient(app).post('/api/auth/register', json={'username': 'cap2', 'password': 'pass12345'})
    TestClient(app).post('/api/auth/register', json={'username': 'm1', 'password': 'pass12345'})
    TestClient(app).post('/api/auth/register', json={'username': 'm2', 'password': 'pass12345'})
    cap = _login(app, 'cap2', 'pass12345')
    xinsheng = _contest(cap.get('/api/contests').json()['data'], '校赛')
    cid = xinsheng['id']
    cap.post(f'/api/contests/{cid}/register')
    tid = cap.post(f'/api/contests/{cid}/teams', json={'name': '复用队'}).json()['data']['id']
    code = cap.post(f'/api/contests/{cid}/teams/{tid}/invites').json()['data']['codes'][0]['code']

    assert _login(app, 'm1', 'pass12345').post(f'/api/contests/{cid}/join', json={'code': code}).status_code == 200
    # 码已被 m1 使用，m2 再用 → 409
    assert _login(app, 'm2', 'pass12345').post(f'/api/contests/{cid}/join', json={'code': code}).status_code == 409


def test_solo_contest_forbids_team(full_app):
    app = full_app
    TestClient(app).post('/api/auth/register', json={'username': 'solo1', 'password': 'pass12345'})
    s1 = _login(app, 'solo1', 'pass12345')
    xinsheng = _contest(s1.get('/api/contests').json()['data'], '新生赛')
    cid = xinsheng['id']
    assert xinsheng['team_mode'] == 'solo'
    assert s1.post(f'/api/contests/{cid}/register').status_code == 200
    # 单人赛不能建队/改名
    assert s1.post(f'/api/contests/{cid}/teams', json={'name': '组队'}).status_code == 409
    # 单人赛不能生成邀请码
    team_id = s1.get(f'/api/contests/{cid}/participation').json()['data']['team_id']
    assert s1.post(f'/api/contests/{cid}/teams/{team_id}/invites').status_code == 409
    # 单人赛不能用邀请码加入
    assert s1.post(f'/api/contests/{cid}/join', json={'code': 'anything'}).status_code == 409


def test_cross_team_403_and_audit(full_app):
    app = full_app
    player_b = _login(app, 'player_B', 'player123')
    xiaosai = _contest(player_b.get('/api/contests').json()['data'], '校赛')
    cid = xiaosai['id']

    from app.db import SessionLocal
    with SessionLocal() as db:
        team_a = db.scalar(select(Team).where(Team.competition_id == cid, Team.name == 'A队'))
        sub_a = db.scalar(select(Submission).where(Submission.team_id == team_a.id))

    assert player_b.get(f'/api/contests/{cid}/teams/{team_a.id}').status_code == 403
    assert player_b.get(f'/api/contests/{cid}/submissions/{sub_a.id}').status_code == 403

    from app.db import SessionLocal
    with SessionLocal() as db:
        denied = db.query(AuditLog).filter(AuditLog.result_code == 'denied').count()
        assert denied >= 2


def test_leave_member_then_captain_solo(full_app):
    app = full_app
    TestClient(app).post('/api/auth/register', json={'username': 'capL', 'password': 'pass12345'})
    TestClient(app).post('/api/auth/register', json={'username': 'memL', 'password': 'pass12345'})
    cap = _login(app, 'capL', 'pass12345')
    cid = _contest(cap.get('/api/contests').json()['data'], '校赛')['id']
    cap.post(f'/api/contests/{cid}/register')
    team = cap.post(f'/api/contests/{cid}/teams', json={'name': '退队测试队'}).json()['data']
    code = cap.post(f'/api/contests/{cid}/teams/{team["id"]}/invites').json()['data']['codes'][0]['code']
    mem = _login(app, 'memL', 'pass12345')
    assert mem.post(f'/api/contests/{cid}/join', json={'code': code}).status_code == 200

    # 普通队员可直接退出
    assert mem.post(f'/api/contests/{cid}/teams/{team["id"]}/leave').status_code == 200
    assert mem.get(f'/api/contests/{cid}/participation').json()['data']['registered'] is False

    # 队长此时为单人队，退出即解散
    assert cap.post(f'/api/contests/{cid}/teams/{team["id"]}/leave').status_code == 200
    assert cap.get(f'/api/contests/{cid}/participation').json()['data']['registered'] is False


def test_captain_leave_dissolves_multi_team(full_app):
    app = full_app
    TestClient(app).post('/api/auth/register', json={'username': 'capD', 'password': 'pass12345'})
    TestClient(app).post('/api/auth/register', json={'username': 'memD', 'password': 'pass12345'})
    cap = _login(app, 'capD', 'pass12345')
    cid = _contest(cap.get('/api/contests').json()['data'], '校赛')['id']
    cap.post(f'/api/contests/{cid}/register')
    team = cap.post(f'/api/contests/{cid}/teams', json={'name': '解散测试队'}).json()['data']
    code = cap.post(f'/api/contests/{cid}/teams/{team["id"]}/invites').json()['data']['codes'][0]['code']
    mem = _login(app, 'memD', 'pass12345')
    assert mem.post(f'/api/contests/{cid}/join', json={'code': code}).status_code == 200

    r = cap.post(f'/api/contests/{cid}/teams/{team["id"]}/leave')
    assert r.status_code == 200
    assert r.json()['data']['dissolved'] is True
    # 队员也被解散（不再报名）
    assert mem.get(f'/api/contests/{cid}/participation').json()['data']['registered'] is False
    assert cap.get(f'/api/contests/{cid}/participation').json()['data']['registered'] is False


def test_unique_team_member_per_competition(full_app):
    """同一用户在同一场比赛只能出现一次（数据库唯一约束兜底）。"""
    import pytest
    from sqlalchemy.exc import IntegrityError
    from app.db import SessionLocal
    from app.models import Competition, TeamMember, User

    with SessionLocal() as db:
        xiaosai = db.scalar(select(Competition).where(Competition.title == '校赛'))
        team_a = db.scalar(select(Team).where(Team.competition_id == xiaosai.id, Team.name == 'A队'))
        team_b = db.scalar(select(Team).where(Team.competition_id == xiaosai.id, Team.name == 'B队'))
        player_a = db.scalar(select(User).where(User.username == 'player_A'))
        assert team_a is not None and team_b is not None
        # player_A 已在 A 队；再往同场的 B 队插一条 → 应触发「同场唯一」约束
        db.add(TeamMember(team_id=team_b.id, user_id=player_a.id,
                          competition_id=xiaosai.id, member_role='member'))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()


def test_batch_invites_unique_and_capacity(full_app):
    """队伍 n 人：队长一次生成 n-1 个唯一邀请码；满员后不能再生成/加入。"""
    app = full_app
    for name in ('capB', 'mB1', 'mB2', 'mB3'):
        TestClient(app).post('/api/auth/register', json={'username': name, 'password': 'pass12345'})
    cap = _login(app, 'capB', 'pass12345')
    cid = _contest(cap.get('/api/contests').json()['data'], '校赛')['id']
    cap.post(f'/api/contests/{cid}/register')
    team = cap.post(f'/api/contests/{cid}/teams', json={'name': '批量邀请队'}).json()['data']
    tid = team['id']

    r = cap.post(f'/api/contests/{cid}/teams/{tid}/invites')
    assert r.status_code == 200, r.text
    data = r.json()['data']
    codes = [x['code'] for x in data['codes']]
    assert data['team_size'] == 3 and data['member_count'] == 1
    assert len(codes) == 2 and len(set(codes)) == 2

    from app.db import SessionLocal
    from app.models import TeamInvite, utcnow
    with SessionLocal() as db:
        rows = db.scalars(select(TeamInvite).where(TeamInvite.team_id == tid)).all()
        assert sorted(x.code for x in rows) == sorted(codes)

    # 一人用第一个码加入后剩 1 个名额：重新生成 → 只生成 1 个新码，旧的未使用码作废
    assert _login(app, 'mB1', 'pass12345').post(f'/api/contests/{cid}/join', json={'code': codes[0]}).status_code == 200
    r2 = cap.post(f'/api/contests/{cid}/teams/{tid}/invites').json()['data']
    new_codes = [x['code'] for x in r2['codes']]
    assert len(new_codes) == 1 and new_codes[0] != codes[0]
    assert _login(app, 'mB2', 'pass12345').post(f'/api/contests/{cid}/join', json={'code': codes[1]}).status_code == 404

    # 用新码加入第 3 人，队伍满员；此时不能再生成邀请码
    assert _login(app, 'mB2', 'pass12345').post(f'/api/contests/{cid}/join', json={'code': new_codes[0]}).status_code == 200
    assert cap.post(f'/api/contests/{cid}/teams/{tid}/invites').status_code == 409

    # 满员后即便有未使用的有效邀请码也不能再加入（容量校验）
    with SessionLocal() as db:
        db.add(TeamInvite(team_id=tid, code='fullteamcode', expires_at=utcnow() + 86400))
        db.commit()
    r3 = _login(app, 'mB3', 'pass12345').post(f'/api/contests/{cid}/join', json={'code': 'fullteamcode'})
    assert r3.status_code == 409
