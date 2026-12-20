"""计分纯函数：动态衰减、血奖、flag 匹配。"""
from types import SimpleNamespace

from app.scoring import blood_bonus, current_score, flag_matches
from app.security import flag_hash


def test_current_score_decay_and_floor():
    ch = SimpleNamespace(initial_score=1000, decay_step=50, low_rate=0.1)
    assert current_score(ch, 0) == 1000
    assert current_score(ch, 1) == 950
    assert current_score(ch, 2) == 900
    assert current_score(ch, 100) == 100  # 下限 initial_score * low_rate


def test_flag_matches_modes():
    stored = flag_hash('flag{abc}')
    assert flag_matches('flag{abc}', stored, 'EXACT') is True
    assert flag_matches(' flag{abc} ', stored, 'EXACT') is True  # 去首尾空白
    assert flag_matches('flag{abd}', stored, 'EXACT') is False

    ci = flag_hash('flag{abc}')
    assert flag_matches('FLAG{ABC}', ci, 'CASE_INSENSITIVE') is True


def test_blood_bonus_rank1_fixed(db_session):
    from app.models import BloodRule
    db = db_session
    db.add(BloodRule(competition_id=1, rank_start=1, rank_end=1, bonus_type='fixed', bonus_value=100))
    db.add(BloodRule(competition_id=1, rank_start=2, rank_end=3, bonus_type='ratio', bonus_value=0.05))
    db.flush()
    amount, btype = blood_bonus(db, 1, 1, 1000)
    assert amount == 100
    assert btype == 'first_blood'
    amount2, btype2 = blood_bonus(db, 1, 2, 1000)
    assert amount2 == 50
    assert btype2 == 'second_blood'
