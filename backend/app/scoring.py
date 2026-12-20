"""计分：动态衰减、血奖、排行榜与 flag 归一化比对。"""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select

from app.deps import current_user
from app.models import BloodRule, Competition, ScoreLedger, Team, User
from app.security import flag_hash

scoreboard_router = APIRouter(prefix='/api/contests', tags=['scoring'])


def normalize_flag(value: str, mode: str) -> str:
    value = value.strip()
    if mode == 'CASE_INSENSITIVE':
        value = value.lower()
    return value


def current_score(challenge, solve_count: int) -> float:
    """第 solve_count 人已解出后，下一位解出的分值（线性衰减 + 下限）。"""
    if solve_count <= 0:
        return float(challenge.initial_score)
    base = float(challenge.initial_score) - float(challenge.decay_step or 0) * solve_count
    floor = float(challenge.initial_score) * float(challenge.low_rate or 0.1)
    return max(base, floor)


def flag_matches(submitted: str, stored_hash: str, mode: str) -> bool:
    return flag_hash(normalize_flag(submitted, mode)) == stored_hash


def blood_bonus(db, competition_id: int, rank: int, base: float) -> tuple[float, str | None]:
    """按 blood_rules 计算血奖；返回 (金额, 计分类型)。"""
    rules = db.scalars(select(BloodRule).where(
        BloodRule.competition_id == competition_id,
        BloodRule.rank_start <= rank,
        BloodRule.rank_end >= rank,
    )).all()
    total = 0.0
    for r in rules:
        total += float(r.bonus_value) if r.bonus_type == 'fixed' else float(r.bonus_value) * base
    type_map = {1: 'first_blood', 2: 'second_blood', 3: 'third_blood'}
    return total, type_map.get(rank)


def solve_count(db, challenge_id: int) -> int:
    return len(db.scalars(select(ScoreLedger).where(
        ScoreLedger.challenge_id == challenge_id, ScoreLedger.score_type == 'solve')).all())


def _challenge_solved_team_ids(db, challenge_id: int) -> set[int]:
    rows = db.scalars(select(ScoreLedger.team_id).where(
        ScoreLedger.challenge_id == challenge_id, ScoreLedger.score_type == 'solve')).all()
    return set(rows)


def scoreboard(db, contest_id: int, frozen_ledger_id: int | None = None) -> list[dict]:
    totals = {}
    totals_stmt = (
        select(ScoreLedger.team_id, func.sum(ScoreLedger.points), func.max(ScoreLedger.created_at))
        .where(ScoreLedger.competition_id == contest_id)
    )
    solved_stmt = (
        select(ScoreLedger.team_id, func.count(func.distinct(ScoreLedger.challenge_id)))
        .where(ScoreLedger.competition_id == contest_id, ScoreLedger.score_type == 'solve')
    )
    if frozen_ledger_id is not None:
        # 榜单冻结：只统计冻结边界（score_ledger.id）之前的积分
        totals_stmt = totals_stmt.where(ScoreLedger.id <= frozen_ledger_id)
        solved_stmt = solved_stmt.where(ScoreLedger.id <= frozen_ledger_id)
    for team_id, total, last in db.execute(totals_stmt.group_by(ScoreLedger.team_id)).all():
        totals[team_id] = (total, last)
    solved = {}
    for team_id, cnt in db.execute(solved_stmt.group_by(ScoreLedger.team_id)).all():
        solved[team_id] = cnt
    rows = []
    for t in db.scalars(select(Team).where(Team.competition_id == contest_id)).all():
        total, last = totals.get(t.id, (None, None))
        rows.append({
            'team_id': t.id, 'team_name': t.name,
            'total_score': round(float(total or 0), 2),
            'solved_count': int(solved.get(t.id, 0)),
            'last_solve_at': int(last or 0),
        })
    rows.sort(key=lambda r: (-r['total_score'], r['last_solve_at'], r['team_id']))
    for i, r in enumerate(rows, 1):
        r['rank'] = i
    return rows


@scoreboard_router.get('/{contest_id}/scoreboard')
def get_scoreboard(contest_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        contest = db.get(Competition, contest_id)
        if contest is None:
            raise HTTPException(404, '比赛不存在')
        frozen_id = contest.dark_mode_ledger_id if contest.is_dark_mode else None
        return {'code': 0, 'message': '获取成功', 'data': {
            'dark': bool(contest.is_dark_mode),
            'list': scoreboard(db, contest_id, frozen_id),
        }}
