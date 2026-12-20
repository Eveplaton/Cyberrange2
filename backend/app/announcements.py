"""赛事公告：管理员 CRUD、选手可见。"""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select

from app.audit import write as write_audit
from app.contests import _team_of_user
from app.deps import current_user
from app.models import Announcement, Competition, User
from app.rbac import has_competition_permission, require_competition_permission
from app.schemas import AnnouncementCreate, AnnouncementUpdate

router = APIRouter(prefix='/api/contests/{contest_id}/announcements', tags=['announcements'])


@router.get('')
def list_announcements(contest_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        if db.get(Competition, contest_id) is None:
            raise HTTPException(404, '比赛不存在')
        if not has_competition_permission(db, contest_id, user.id) and _team_of_user(db, contest_id, user.id) is None:
            raise HTTPException(403, '请先报名本场赛事')
        rows = db.scalars(select(Announcement).where(Announcement.competition_id == contest_id)
                          .order_by(Announcement.id.desc())).all()
        return {'code': 0, 'message': '获取成功', 'data': [
            {'id': a.id, 'title': a.title, 'content': a.content, 'created_at': a.created_at} for a in rows]}


@router.post('')
def create_announcement(contest_id: int, body: AnnouncementCreate, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_competition_permission(db, contest_id, user.id, action='announcement.create')
        a = Announcement(competition_id=contest_id, title=body.title.strip(), content=body.content)
        db.add(a)
        db.flush()
        write_audit(db, actor_id=user.id, action='announcement.create', result='success',
                    target=f'announcement:{a.id}', after={'title': a.title})
        db.commit()
        return {'code': 0, 'message': '发布成功', 'data': {'id': a.id}}


@router.patch('/{aid}')
def update_announcement(contest_id: int, aid: int, body: AnnouncementUpdate, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_competition_permission(db, contest_id, user.id, action='announcement.update')
        a = db.get(Announcement, aid)
        if a is None or a.competition_id != contest_id:
            raise HTTPException(404, '公告不存在')
        if body.title is not None:
            a.title = body.title
        if body.content is not None:
            a.content = body.content
        write_audit(db, actor_id=user.id, action='announcement.update', result='success', target=f'announcement:{aid}')
        db.commit()
        return {'code': 0, 'message': '已更新', 'data': {'id': a.id}}


@router.delete('/{aid}')
def delete_announcement(contest_id: int, aid: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_competition_permission(db, contest_id, user.id, action='announcement.delete')
        a = db.get(Announcement, aid)
        if a is None or a.competition_id != contest_id:
            raise HTTPException(404, '公告不存在')
        write_audit(db, actor_id=user.id, action='announcement.delete', result='success',
                    target=f'announcement:{aid}', before={'title': a.title})
        db.delete(a)
        db.commit()
        return {'code': 0, 'message': '已删除', 'data': None}
