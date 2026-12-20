"""seed 幂等性：两次 seed 不重复、关键演示数据齐全。"""
from sqlalchemy import select

from app.models import (
    Announcement,
    BloodRule,
    Challenge,
    ChallengeImage,
    Competition,
    Permission,
    Role,
    ScoreLedger,
    Submission,
    Team,
    User,
)


def _all(db, model):
    return db.scalars(select(model)).all()


def test_seed_idempotent():
    from app.db import Base, SessionLocal, engine
    from app.seed import seed

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    seed()
    seed()  # 第二次运行不应报错、不应重复

    with SessionLocal() as db:
        # 账号
        assert {u.username for u in _all(db, User)} == {'admin', 'player_A', 'player_B'}
        # 角色
        assert {r.code for r in _all(db, Role)} == {'admin', 'player'}
        # 全平台权限 4 条（不含赛事级）
        codes = {p.code for p in _all(db, Permission) if not p.code.startswith('competition:manage:')}
        assert {'user:manage', 'role:manage', 'contest:manage', 'audit:view'} <= codes

        # 赛事
        titles = {c.title for c in _all(db, Competition)}
        assert {'新生赛', '校赛'} <= titles
        xiaosai = db.scalar(select(Competition).where(Competition.title == '校赛'))

        # 赛事级权限已生成（供「新生赛裁判」等角色勾选）
        assert any(p.code == f'competition:manage:{xiaosai.id}' for p in _all(db, Permission))

        # 校赛题目：3 静态 + 1 动态
        chs = _all(db, Challenge)
        static = [c for c in chs if c.competition_id == xiaosai.id and c.is_dynamic == 0]
        dynamic = [c for c in chs if c.competition_id == xiaosai.id and c.is_dynamic == 1]
        assert len(static) == 3
        assert len(dynamic) == 1
        assert all(c.static_flag and not c.static_flag.startswith('flag{') for c in static)  # flag 只存哈希
        assert dynamic[0].static_flag is None
        assert len(_all(db, ChallengeImage)) >= 1

        # 公告 / 血奖
        assert len(_all(db, Announcement)) >= 1
        assert len(_all(db, BloodRule)) >= 2

        # 队伍 A/B 与提交/计分/实例
        teams = [t for t in _all(db, Team) if t.competition_id == xiaosai.id]
        assert {t.name for t in teams} == {'A队', 'B队'}
        assert len(_all(db, Submission)) >= 1
        assert len(_all(db, ScoreLedger)) >= 1
