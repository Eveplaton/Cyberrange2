"""幂等 seed：角色/权限/admin + 演示赛事/队伍/题目/公告/血奖/实例。

重复运行不报错、不重复插入（每类实体按唯一键查重）。
"""
import hashlib
from pathlib import Path

from sqlalchemy import select

from app.config import settings
from app.db import SessionLocal
from app.models import (
    Announcement,
    BloodRule,
    Challenge,
    ChallengeAttachment,
    ChallengeImage,
    ChallengeImagePort,
    Competition,
    Instance,
    Role,
    ScoreLedger,
    Submission,
    Team,
    TeamMember,
    User,
    UserRole,
    utcnow,
)
from app.rbac import (
    ensure_admin_permissions,
    ensure_competition_permission,
    ensure_global_permissions,
)
from app.security import encrypt_flag, flag_hash, hash_password, mask_value


def _seed_rbac(db):
    ensure_global_permissions(db)
    admin = db.scalar(select(Role).where(Role.code == 'admin'))
    if admin is None:
        admin = Role(code='admin', name='管理员')
        db.add(admin)
        db.flush()
    admin.name = '管理员'
    player = db.scalar(select(Role).where(Role.code == 'player'))
    if player is None:
        player = Role(code='player', name='选手')
        db.add(player)
        db.flush()
    player.name = '选手'
    db.flush()
    ensure_admin_permissions(db)
    return admin, player


def _bind_role(db, user, role):
    if db.get(UserRole, (user.id, role.id, 0)) is None:
        db.add(UserRole(user_id=user.id, role_id=role.id, competition_id=0))


def _ensure_user(db, username, password):
    user = db.scalar(select(User).where(User.username == username))
    if user is None:
        user = User(username=username, password_hash=hash_password(password))
        db.add(user)
        db.flush()
    return user


def _ensure_challenge(db, contest, *, title, category, difficulty, score, decay, flag=None,
                      is_dynamic=0, flag_env_name=None, description=''):
    ch = db.scalar(select(Challenge).where(
        Challenge.competition_id == contest.id, Challenge.title == title))
    if ch is None:
        ch = Challenge(competition_id=contest.id, title=title, initial_score=score, is_dynamic=is_dynamic)
        db.add(ch)
        db.flush()
    ch.category = category
    ch.difficulty = difficulty
    ch.description = description
    ch.initial_score = score
    ch.decay_step = decay
    ch.low_rate = 0.1
    ch.flag_check_mode = 'EXACT'
    ch.is_published = 1
    ch.static_flag = flag_hash(flag) if flag is not None else None
    db.flush()
    if is_dynamic:
        img = db.scalar(select(ChallengeImage).where(ChallengeImage.challenge_id == ch.id))
        if img is None:
            img = ChallengeImage(challenge_id=ch.id, docker_image='cyberrange/web-signin:latest',
                                 flag_env_name=flag_env_name or 'FLAG')
            db.add(img)
            db.flush()
        img.docker_image = 'cyberrange/web-signin:latest'
        img.flag_env_name = flag_env_name or 'FLAG'
        if not db.scalar(select(ChallengeImagePort).where(ChallengeImagePort.image_id == img.id)):
            db.add(ChallengeImagePort(image_id=img.id, container_port=80, protocol='tcp'))
    return ch


def seed() -> None:
    with SessionLocal() as db:
        admin_role, player_role = _seed_rbac(db)

        admin = _ensure_user(db, 'admin', 'admin12345')
        _bind_role(db, admin, admin_role)
        player_a = _ensure_user(db, 'player_A', 'player123')
        _bind_role(db, player_a, player_role)
        player_b = _ensure_user(db, 'player_B', 'player123')
        _bind_role(db, player_b, player_role)

        # 赛事
        now = utcnow()
        xinsheng = db.scalar(select(Competition).where(Competition.title == '新生赛'))
        if xinsheng is None:
            xinsheng = Competition(title='新生赛', status='draft')
            db.add(xinsheng)
            db.flush()
        xinsheng.status = 'draft'
        xinsheng.team_mode = 'solo'
        xinsheng.start_at = now + 86400
        xinsheng.end_at = now + 86400 * 3

        xiaosai = db.scalar(select(Competition).where(Competition.title == '校赛'))
        if xiaosai is None:
            xiaosai = Competition(title='校赛', status='running')
            db.add(xiaosai)
            db.flush()
        xiaosai.status = 'running'
        xiaosai.team_mode = 'team'
        xiaosai.team_size = 3
        xiaosai.start_at = now - 3600
        xiaosai.end_at = now + 86400 * 7
        db.flush()
        ensure_competition_permission(db, xinsheng)
        ensure_competition_permission(db, xiaosai)

        # 校赛队伍
        team_a = db.scalar(select(Team).where(Team.competition_id == xiaosai.id, Team.name == 'A队'))
        if team_a is None:
            team_a = Team(competition_id=xiaosai.id, name='A队', status='active')
            db.add(team_a)
            db.flush()
        team_b = db.scalar(select(Team).where(Team.competition_id == xiaosai.id, Team.name == 'B队'))
        if team_b is None:
            team_b = Team(competition_id=xiaosai.id, name='B队', status='active')
            db.add(team_b)
            db.flush()
        if db.get(TeamMember, (team_a.id, player_a.id)) is None:
            db.add(TeamMember(team_id=team_a.id, user_id=player_a.id, competition_id=xiaosai.id, member_role='captain', joined_at=now))
        if db.get(TeamMember, (team_b.id, player_b.id)) is None:
            db.add(TeamMember(team_id=team_b.id, user_id=player_b.id, competition_id=xiaosai.id, member_role='captain', joined_at=now))

        # 血奖规则
        if not db.scalar(select(BloodRule).where(BloodRule.competition_id == xiaosai.id)):
            db.add(BloodRule(competition_id=xiaosai.id, rank_start=1, rank_end=1, bonus_type='fixed', bonus_value=100))
            db.add(BloodRule(competition_id=xiaosai.id, rank_start=2, rank_end=3, bonus_type='ratio', bonus_value=0.05))

        # 题目：3 静态 + 1 动态
        web = _ensure_challenge(db, xiaosai, title='Web 签到', category='web', difficulty='easy',
                                score=1000, decay=50, flag='flag{web_signin}',
                                description='一个最简单的 Web 签到题，flag 就藏在页面里。')
        _ensure_challenge(db, xiaosai, title='古典密码', category='crypto', difficulty='easy',
                          score=800, decay=40, flag='flag{crypto_easy}',
                          description='对经典密码学的一次热身。')
        _ensure_challenge(db, xiaosai, title='找不同', category='misc', difficulty='medium',
                          score=1200, decay=60, flag='flag{misc_puzzle}',
                          description='在两张图之间找出隐藏的信息。')
        dyn = _ensure_challenge(db, xiaosai, title='Web 动态靶标', category='web', difficulty='hard',
                                score=1500, decay=80, flag=None, is_dynamic=1, flag_env_name='FLAG',
                                description='动态靶标：每人一套环境，flag 独立签发。')

        # 演示附件（Web 签到题）
        attach = db.scalar(select(ChallengeAttachment).where(
            ChallengeAttachment.challenge_id == web.id,
            ChallengeAttachment.file_name == 'web_signin_hint.txt'))
        upload_dir = Path(settings.upload_dir)
        upload_dir.mkdir(parents=True, exist_ok=True)
        demo_file = upload_dir / 'web_signin_hint.txt'
        demo_file.write_text('hint: 查看页面源代码，flag 就在 HTML 注释里。\n', encoding='utf-8')
        if attach is None:
            attach = ChallengeAttachment(challenge_id=web.id, file_name='web_signin_hint.txt', file_url='')
            db.add(attach)
            db.flush()
        attach.file_url = str(demo_file)
        attach.file_size = demo_file.stat().st_size
        attach.file_hash = hashlib.sha256(demo_file.read_bytes()).hexdigest()

        # 公告
        if not db.scalar(select(Announcement).where(Announcement.competition_id == xiaosai.id)):
            db.add(Announcement(competition_id=xiaosai.id, title='欢迎参加校赛',
                                content='提交 flag 即可计分，祝各位取得好成绩。'))

        # player_A 已解出 Web 签到 + 一个运行中的动态实例
        if not db.scalar(select(Submission).where(Submission.team_id == team_a.id, Submission.challenge_id == web.id)):
            sub = Submission(competition_id=xiaosai.id, team_id=team_a.id, user_id=player_a.id,
                             challenge_id=web.id, submitted_flag=mask_value('flag{web_signin}'), is_correct=1)
            db.add(sub)
            db.flush()
            db.add(ScoreLedger(competition_id=xiaosai.id, team_id=team_a.id, challenge_id=web.id,
                               submission_id=sub.id, score_type='solve', points=web.initial_score,
                               blood_rank=1, idem_key=f'solve:{team_a.id}:{web.id}', reason='一血'))
        if not db.scalar(select(Instance).where(Instance.team_id == team_a.id, Instance.challenge_id == dyn.id)):
            dyn_flag = 'flag{dyn_a_1f2e3d4c}'
            db.add(Instance(competition_id=xiaosai.id, team_id=team_a.id, challenge_id=dyn.id,
                            started_by=player_a.id,
                            dynamic_flag=encrypt_flag(dyn_flag, dyn.id, settings.session_key),
                            status='running', expires_at=now + 3600))

        db.commit()
