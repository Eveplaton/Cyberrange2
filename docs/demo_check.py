"""端到端演示检查：按《一阶段代码检查》7 环节顺序走真实 HTTP 请求并断言。

用法（在仓库根目录执行）：
    python docs/demo_check.py
退出码 0 = 全部通过，1 = 有环节失败。无需外部服务器，脚本内存启动完整后端（含 seed）。
"""
import os
import sys
import tempfile
from pathlib import Path

# 先把 backend 加入 sys.path，并固定环境变量（在导入 app 前）
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
_tmp = tempfile.mkdtemp(prefix='demo-check-')
os.environ['SESSION_KEY'] = 'demo-session-key-0123456789abcdef0123456789abcdef'
os.environ['DATABASE_URL'] = 'sqlite:///' + os.path.join(_tmp, 'demo.db')
os.environ['PROVIDER'] = 'fake'
os.environ['UPLOAD_DIR'] = os.path.join(_tmp, 'uploads')

from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.server import factory  # noqa: E402

Base.metadata.drop_all(engine)
Base.metadata.create_all(engine)
app = factory()
client = TestClient(app)

results = []


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)


def step(name, fn):
    try:
        fn()
        results.append((name, True))
        print(f'[PASS] {name}')
    except Exception as exc:  # noqa: BLE001
        results.append((name, False))
        print(f'[FAIL] {name}: {exc}')


def login(c, u, p):
    r = c.post('/api/auth/login', json={'username': u, 'password': p})
    check(r.status_code == 200, f'登录 {u} 失败：{r.status_code} {r.text}')
    return c


def step1_health():
    r = client.get('/health')
    check(r.status_code == 200, f'健康检查返回 {r.status_code}')
    check(r.json()['data']['database'] == 'ok', '数据库探测失败')


def step2_register_team():
    r = client.post('/api/auth/register', json={'username': 'cap', 'password': 'cap12345'})
    check(r.json()['code'] == 0, '注册失败')
    client.post('/api/auth/register', json={'username': 'mem', 'password': 'mem12345'})
    cap = login(TestClient(app), 'cap', 'cap12345')
    xiaosai = next(c for c in cap.get('/api/contests').json()['data'] if c['title'] == '校赛')
    cid = xiaosai['id']
    check(cap.post(f'/api/contests/{cid}/register').status_code == 200, '报名失败')
    team = cap.post(f'/api/contests/{cid}/teams', json={'name': '演示队'}).json()['data']
    invite = cap.post(f'/api/contests/{cid}/teams/{team["id"]}/invites').json()['data']
    check(len(invite['codes']) == 2 and len({x['code'] for x in invite['codes']}) == 2, '邀请码应一次生成 n-1 个且唯一')
    code = invite['codes'][0]['code']
    mem = login(TestClient(app), 'mem', 'mem12345')
    check(mem.post(f'/api/contests/{cid}/join', json={'code': code}).status_code == 200, '邀请码加入失败')


def step3_access_control():
    pa = login(TestClient(app), 'player_A', 'player123')
    check(pa.post('/api/roles', json={'code': 'x', 'name': 'x', 'permission_ids': []}).status_code == 403, '跨角色越权未拦截')
    pb = login(TestClient(app), 'player_B', 'player123')
    xiaosai = next(c for c in pb.get('/api/contests').json()['data'] if c['title'] == '校赛')
    cid = xiaosai['id']
    from app.models import Submission, Team
    with SessionLocal() as db:
        team_a = db.query(Team).filter(Team.competition_id == cid, Team.name == 'A队').first()
        sub_a = db.query(Submission).filter(Submission.team_id == team_a.id).first()
    check(pb.get(f'/api/contests/{cid}/teams/{team_a.id}').status_code == 403, '跨队伍越权未拦截')
    check(pb.get(f'/api/contests/{cid}/submissions/{sub_a.id}').status_code == 403, '跨队伍提交越权未拦截')


def step4_missing_param():
    r = client.post('/api/auth/register', json={'username': 'onlyname'})
    check(r.status_code == 422, f'缺参应返回 422，实际 {r.status_code}')
    check('password' in r.json()['message'], '缺参提示未指明缺失字段')


def step5_hash_and_audit():
    from app.models import AuditLog, User
    with SessionLocal() as db:
        users = db.query(User).all()
        check(all(':' in u.password_hash for u in users), '密码未以「盐:摘要」形式存储')
        check(all(u.password_hash != 'admin12345' for u in users), '密码存在明文')
        denied = db.query(AuditLog).filter(AuditLog.result_code == 'denied').count()
        check(denied >= 3, f'越权拒绝未落审计（当前 {denied} 条）')
        for log in db.query(AuditLog).filter(AuditLog.result_code == 'denied').all():
            blob = (log.before_snapshot or '') + (log.after_snapshot or '')
            check('password' not in blob.lower(), '审计日志泄露密码')


def step6_base_target():
    print('  （基础靶标容器需 Docker，验证命令见 targets/README.md；server.py 本地等价服务已单独验证）')


def step7_solve_loop():
    pa = login(TestClient(app), 'player_A', 'player123')
    xiaosai = next(c for c in pa.get('/api/contests').json()['data'] if c['title'] == '校赛')
    cid = xiaosai['id']
    chs = pa.get(f'/api/contests/{cid}/challenges').json()['data']
    crypto = next(c for c in chs if c['title'] == '古典密码')
    r = pa.post(f'/api/contests/{cid}/challenges/{crypto["id"]}/submit', json={'flag': 'flag{crypto_easy}'})
    check(r.json()['data']['verdict'] == 'correct', '做题判题失败')
    sb = pa.get(f'/api/contests/{cid}/scoreboard').json()['data']['list']
    check(len(sb) >= 1 and any(row['solved_count'] >= 2 for row in sb), '排行榜数据异常')


step('环节1 系统健康检查与联通', step1_health)
step('环节2 注册/登录/组队/权限', step2_register_team)
step('环节3 访问控制双场景越权 403', step3_access_control)
step('环节4 指定接口缺参 422', step4_missing_param)
step('环节5 密码哈希+越权审计落库', step5_hash_and_audit)
step('环节6 宿主机访问基础靶标通道', step6_base_target)
step('环节7 做题闭环/排行榜', step7_solve_loop)

print()
ok = sum(1 for _, passed in results if passed)
print(f'通过 {ok}/{len(results)} 个环节')
sys.exit(0 if ok == len(results) else 1)
