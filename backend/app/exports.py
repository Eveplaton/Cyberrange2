"""导出：成绩、答题日志、WriteUp（CSV，本场管理员）。"""
import csv
import io

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from app.deps import current_user
from app.models import Challenge, Competition, ScoreLedger, Submission, Team, User, Writeup
from app.rbac import require_competition_permission
from app.scoring import scoreboard

router = APIRouter(prefix='/api/contests/{contest_id}/export', tags=['export'])


def _csv_response(filename: str, header: list[str], rows: list[list]) -> StreamingResponse:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(header)
    writer.writerows(rows)
    # BOM 让 Excel 正确识别 UTF-8 中文
    data = '\ufeff' + buf.getvalue()
    return StreamingResponse(
        iter([data]), media_type='text/csv; charset=utf-8',
        headers={'Content-Disposition': f'attachment; filename="{filename}"'})


@router.get('/scoreboard')
def export_scoreboard(contest_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_competition_permission(db, contest_id, user.id, action='export.scoreboard')
        rows = scoreboard(db, contest_id)
        return _csv_response('scoreboard.csv', ['排名', '队伍', '总分', '解题数'],
                             [[r['rank'], r['team_name'], r['total_score'], r['solved_count']] for r in rows])


@router.get('/submissions')
def export_submissions(contest_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_competition_permission(db, contest_id, user.id, action='export.submissions')
        rows = db.execute(
            select(Submission, Team.name, User.username, Challenge.title, ScoreLedger.points)
            .join(Team, Team.id == Submission.team_id)
            .join(User, User.id == Submission.user_id)
            .join(Challenge, Challenge.id == Submission.challenge_id)
            .outerjoin(ScoreLedger, ScoreLedger.submission_id == Submission.id)
            .where(Submission.competition_id == contest_id)
            .order_by(Submission.id)
        ).all()
        return _csv_response(
            'submissions.csv',
            ['提交时间', '队伍', '用户名', '题目', '提交Flag(脱敏)', '是否正确', '得分'],
            [[sub.created_at, team_name, username, title, sub.submitted_flag,
              '是' if sub.is_correct else '否', round(float(points or 0), 2)]
             for sub, team_name, username, title, points in rows])


@router.get('/writeups')
def export_writeups(contest_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_competition_permission(db, contest_id, user.id, action='export.writeups')
        rows = db.execute(
            select(Writeup, Challenge.title, Team.name, User.username)
            .join(Challenge, Challenge.id == Writeup.challenge_id)
            .outerjoin(Team, Team.id == Writeup.team_id)
            .outerjoin(User, User.id == Writeup.user_id)
            .where(Writeup.competition_id == contest_id)
            .order_by(Writeup.challenge_id, Writeup.id)
        ).all()
        return _csv_response(
            'writeups.csv',
            ['题目', '队伍', '作者', '标题', '内容', '提交时间'],
            [[title, team_name or '', username or '', w.title, w.content or '', w.created_at]
             for w, title, team_name, username in rows])
