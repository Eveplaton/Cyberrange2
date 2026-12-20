"""WriteUp（解题报告）：解出后可提交。"""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select

from app.audit import write as write_audit
from app.contests import _team_of_user
from app.deps import current_user
from app.models import Challenge, Competition, ScoreLedger, User, Writeup
from app.rbac import has_competition_permission
from app.schemas import WriteupCreate

router = APIRouter(prefix='/api/contests/{contest_id}/challenges/{challenge_id}/writeups', tags=['writeups'])


@router.get('')
def list_writeups(contest_id: int, challenge_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        c = db.get(Challenge, challenge_id)
        if db.get(Competition, contest_id) is None or c is None or c.competition_id != contest_id:
            raise HTTPException(404, '题目不存在')
        if not has_competition_permission(db, contest_id, user.id) and _team_of_user(db, contest_id, user.id) is None:
            raise HTTPException(403, '请先报名本场赛事')
        rows = db.execute(
            select(Writeup, User.username)
            .join(User, User.id == Writeup.user_id)
            .where(Writeup.competition_id == contest_id, Writeup.challenge_id == challenge_id)
            .order_by(Writeup.id.desc())
        ).all()
        return {'code': 0, 'message': '获取成功', 'data': [
            {'id': w.id, 'title': w.title, 'content': w.content, 'author': username, 'created_at': w.created_at}
            for w, username in rows]}


@router.post('')
def create_writeup(contest_id: int, challenge_id: int, body: WriteupCreate, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        c = db.get(Challenge, challenge_id)
        if db.get(Competition, contest_id) is None or c is None or c.competition_id != contest_id:
            raise HTTPException(404, '题目不存在')
        team = _team_of_user(db, contest_id, user.id)
        if team is None:
            raise HTTPException(403, '请先报名本场赛事')
        solved = db.scalar(select(ScoreLedger).where(
            ScoreLedger.team_id == team.id, ScoreLedger.challenge_id == challenge_id,
            ScoreLedger.score_type == 'solve'))
        if solved is None:
            raise HTTPException(403, '解出该题后才能提交 WriteUp')
        w = Writeup(competition_id=contest_id, challenge_id=challenge_id, team_id=team.id,
                    user_id=user.id, title=body.title.strip(), content=body.content)
        db.add(w)
        db.flush()
        write_audit(db, actor_id=user.id, action='writeup.create', result='success',
                    target=f'writeup:{w.id}', after={'title': w.title})
        db.commit()
        return {'code': 0, 'message': '提交成功', 'data': {'id': w.id}}
