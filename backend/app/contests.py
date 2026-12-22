"""赛事、报名、组队与邀请码、本场名单、队伍/提交资源鉴权。"""
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy import delete, func, select

from app.audit import write as write_audit
from app.deps import current_user
from app.models import (
    Announcement,
    BloodRule,
    Challenge,
    ChallengeAttachment,
    ChallengeImage,
    ChallengeImagePort,
    CheatLog,
    Competition,
    ContainerPortMapping,
    Instance,
    InstanceContainer,
    RolePermission,
    ScoreLedger,
    Submission,
    Team,
    TeamInvite,
    TeamMember,
    User,
    UserRole,
    Writeup,
    utcnow,
)
from app.rbac import (
    CONTEST_MANAGE,
    ensure_competition_permission,
    has_competition_permission,
    require_competition_permission,
    require_permission,
)
from app.schemas import ContestCreate, ContestUpdate, JoinByCode, ParticipantAdd, ParticipantStatus, TeamCreate

router = APIRouter(prefix='/api/contests', tags=['contests'])


def _team_of_user(db, contest_id: int, user_id: int) -> Team | None:
    return db.scalar(
        select(Team).join(TeamMember, TeamMember.team_id == Team.id)
        .where(Team.competition_id == contest_id, TeamMember.user_id == user_id))


def _contest_view(db, c: Competition, user_id: int) -> dict:
    team = _team_of_user(db, c.id, user_id)
    return {
        'id': c.id, 'title': c.title, 'status': c.status,
        'team_mode': c.team_mode,
        'team_size': c.team_size,
        'start_at': c.start_at, 'end_at': c.end_at,
        'is_dark_mode': c.is_dark_mode,
        'timeout_minutes': c.timeout_minutes,
        'timeout_rate': c.timeout_rate,
        'can_manage': has_competition_permission(db, c.id, user_id),
        'registered': team is not None,
        'participant_status': team.status if team else None,
        'team_id': team.id if team else None,
        'team_name': team.name if team else None,
    }


def _team_resource_or_403(db, contest_id: int, team_id: int, user_id: int, action: str | None = None) -> Team:
    team = db.get(Team, team_id)
    if team is None or team.competition_id != contest_id:
        raise HTTPException(404, '队伍不存在')
    is_member = db.get(TeamMember, (team_id, user_id)) is not None
    if not is_member and not has_competition_permission(db, contest_id, user_id):
        write_audit(db, actor_id=user_id, action=action or 'team.access',
                    result='denied', target=f'team:{team_id}')
        db.commit()
        raise HTTPException(403, '无权访问该队伍的资源')
    return team


# ------------------------------------------------------------------ 赛事
@router.get('')
def list_contests(request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        rows = db.scalars(select(Competition).order_by(Competition.id)).all()
        return {'code': 0, 'message': '获取成功', 'data': [_contest_view(db, c, user.id) for c in rows]}


@router.get('/{contest_id}')
def contest_detail(contest_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        c = db.get(Competition, contest_id)
        if c is None:
            raise HTTPException(404, '比赛不存在')
        return {'code': 0, 'message': '获取成功', 'data': _contest_view(db, c, user.id)}


@router.post('')
def create_contest(body: ContestCreate, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_permission(db, user.id, CONTEST_MANAGE, action='contest.create')
        c = Competition(title=body.title.strip(), status='draft', team_mode=body.team_mode,
                        team_size=body.team_size, start_at=body.start_at, end_at=body.end_at)
        db.add(c)
        db.flush()
        ensure_competition_permission(db, c)
        write_audit(db, actor_id=user.id, action='contest.create', result='success',
                    target=f'competition:{c.id}', after={'title': c.title})
        db.commit()
        return {'code': 0, 'message': '创建成功', 'data': {'id': c.id, 'title': c.title}}


@router.patch('/{contest_id}')
def update_contest(contest_id: int, body: ContestUpdate, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_competition_permission(db, contest_id, user.id, action='contest.update')
        c = db.get(Competition, contest_id)
        if c is None:
            raise HTTPException(404, '比赛不存在')
        fields = body.model_dump(exclude_unset=True)
        # 状态切换副作用：暂停记 paused_start，恢复记 paused_end
        if 'status' in fields and fields['status'] != c.status:
            new_status = fields['status']
            if new_status == 'paused':
                c.paused_start = utcnow()
            elif new_status == 'running' and c.status == 'paused':
                c.paused_end = utcnow()
        # 冻结副作用：首次冻结记 dark_mode_time 与冻结边界（score_ledger.id）
        if 'is_dark_mode' in fields and fields['is_dark_mode'] and not c.is_dark_mode:
            c.dark_mode_time = utcnow()
            c.dark_mode_ledger_id = db.scalar(
                select(func.max(ScoreLedger.id)).where(ScoreLedger.competition_id == contest_id)) or 0
        before = {'status': c.status, 'is_dark_mode': c.is_dark_mode}
        for key, value in fields.items():
            setattr(c, key, value)
        write_audit(db, actor_id=user.id, action='contest.update', result='success',
                    target=f'competition:{contest_id}', before=before,
                    after={'status': c.status, 'is_dark_mode': c.is_dark_mode})
        db.commit()
        return {'code': 0, 'message': '已更新', 'data': _contest_view(db, c, user.id)}


@router.delete('/{contest_id}')
def delete_contest(contest_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_permission(db, user.id, CONTEST_MANAGE, action='contest.delete')
        c = db.get(Competition, contest_id)
        if c is None:
            raise HTTPException(404, '比赛不存在')
        _cascade_delete_contest(db, contest_id)
        write_audit(db, actor_id=user.id, action='contest.delete', result='success',
                    target=f'competition:{contest_id}', before={'title': c.title})
        db.delete(c)
        db.commit()
        return {'code': 0, 'message': '已删除', 'data': None}


def _cascade_delete_contest(db, contest_id: int) -> None:
    """按外键依赖顺序级联清理本场全部数据。"""
    db.execute(delete(ScoreLedger).where(ScoreLedger.competition_id == contest_id))
    db.execute(delete(CheatLog).where(CheatLog.competition_id == contest_id))
    db.execute(delete(Submission).where(Submission.competition_id == contest_id))
    inst_ids = select(Instance.id).where(Instance.competition_id == contest_id)
    db.execute(delete(ContainerPortMapping).where(
        ContainerPortMapping.instance_container_id.in_(select(InstanceContainer.id).where(InstanceContainer.instance_id.in_(inst_ids)))))
    db.execute(delete(InstanceContainer).where(InstanceContainer.instance_id.in_(inst_ids)))
    db.execute(delete(Instance).where(Instance.competition_id == contest_id))
    db.execute(delete(Writeup).where(Writeup.competition_id == contest_id))
    ch_ids = select(Challenge.id).where(Challenge.competition_id == contest_id)
    img_ids = select(ChallengeImage.id).where(ChallengeImage.challenge_id.in_(ch_ids))
    db.execute(delete(ChallengeImagePort).where(ChallengeImagePort.image_id.in_(img_ids)))
    db.execute(delete(ChallengeImage).where(ChallengeImage.challenge_id.in_(ch_ids)))
    db.execute(delete(ChallengeAttachment).where(ChallengeAttachment.challenge_id.in_(ch_ids)))
    db.execute(delete(Challenge).where(Challenge.competition_id == contest_id))
    team_ids = select(Team.id).where(Team.competition_id == contest_id)
    db.execute(delete(TeamInvite).where(TeamInvite.team_id.in_(team_ids)))
    db.execute(delete(TeamMember).where(TeamMember.team_id.in_(team_ids)))
    db.execute(delete(Team).where(Team.competition_id == contest_id))
    db.execute(delete(BloodRule).where(BloodRule.competition_id == contest_id))
    db.execute(delete(Announcement).where(Announcement.competition_id == contest_id))
    # 赛事级权限：删除 permission + role_permissions + 本场 user_roles
    from app.models import Permission
    perm = db.scalar(select(Permission).where(Permission.code == f'competition:manage:{contest_id}'))
    if perm is not None:
        db.execute(delete(RolePermission).where(RolePermission.permission_id == perm.id))
        db.execute(delete(UserRole).where(UserRole.competition_id == contest_id))
        db.execute(delete(Permission).where(Permission.id == perm.id))


# ------------------------------------------------------------------ 报名 / 组队
@router.post('/{contest_id}/register')
def register_contest(contest_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        c = db.get(Competition, contest_id)
        if c is None:
            raise HTTPException(404, '比赛不存在')
        if c.status == 'ended':
            raise HTTPException(409, '比赛已结束，不能报名')
        if has_competition_permission(db, contest_id, user.id):
            raise HTTPException(409, '本场赛事的管理人员不能报名参赛')
        if _team_of_user(db, contest_id, user.id) is not None:
            raise HTTPException(409, '你已报名本场赛事')
        team = Team(competition_id=contest_id, name=user.username, status='active')
        db.add(team)
        db.flush()
        db.add(TeamMember(team_id=team.id, user_id=user.id, competition_id=contest_id, member_role='captain', joined_at=utcnow()))
        write_audit(db, actor_id=user.id, action='contest.register', result='success',
                    target=f'competition:{contest_id}', after={'team_id': team.id})
        db.commit()
        return {'code': 0, 'message': '报名成功', 'data': {'team_id': team.id, 'team_name': team.name}}


@router.get('/{contest_id}/participation')
def participation(contest_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        team = _team_of_user(db, contest_id, user.id)
        return {'code': 0, 'message': '获取成功', 'data': {
            'registered': team is not None,
            'status': team.status if team else None,
            'team_id': team.id if team else None,
            'team_name': team.name if team else None,
        }}


@router.post('/{contest_id}/teams')
def create_team(contest_id: int, body: TeamCreate, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        c = db.get(Competition, contest_id)
        if c is None:
            raise HTTPException(404, '比赛不存在')
        if c.team_mode == 'solo':
            raise HTTPException(409, '单人赛不支持组队')
        team = _team_of_user(db, contest_id, user.id)
        if team is None:
            raise HTTPException(409, '请先报名本场赛事')
        members = db.scalars(select(TeamMember).where(TeamMember.team_id == team.id)).all()
        if len(members) > 1:
            raise HTTPException(409, '当前队伍已有其他成员，请先退出后再建队')
        dup = db.scalar(select(Team).where(Team.competition_id == contest_id,
                                           Team.name == body.name.strip(), Team.id != team.id))
        if dup is not None:
            return JSONResponse(status_code=200, content={'code': 1001, 'message': '队名已存在', 'data': None})
        before = team.name
        team.name = body.name.strip()
        write_audit(db, actor_id=user.id, action='team.create', result='success',
                    target=f'team:{team.id}', before={'name': before}, after={'name': team.name})
        db.commit()
        return {'code': 0, 'message': '队伍已创建', 'data': {'id': team.id, 'name': team.name}}


@router.post('/{contest_id}/teams/{team_id}/invites')
def create_invite(contest_id: int, team_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        team = _team_resource_or_403(db, contest_id, team_id, user.id, action='team.invite')
        c = db.get(Competition, contest_id)
        if c is not None and c.team_mode == 'solo':
            raise HTTPException(409, '单人赛不支持组队')
        member = db.get(TeamMember, (team_id, user.id))
        if member is None or member.member_role != 'captain':
            raise HTTPException(403, '只有队长能生成邀请码')
        team_size = max(2, c.team_size if c is not None else 3)
        member_count = db.scalar(select(func.count()).select_from(TeamMember).where(TeamMember.team_id == team_id)) or 0
        need = max(0, team_size - member_count)  # 队伍 n 人：队长 1 人时一次生成 n-1 个邀请码
        if need == 0:
            raise HTTPException(409, '队伍人数已满，无需邀请码')
        # 重新生成时作废本队尚未使用的旧邀请码，确保可用邀请码不超过剩余名额
        db.execute(delete(TeamInvite).where(TeamInvite.team_id == team_id, TeamInvite.used_by.is_(None)))
        expires_at = utcnow() + 86400
        codes: list[str] = []
        for _ in range(need):
            for _try in range(10):
                code = secrets.token_urlsafe(8)
                if code not in codes and db.scalar(select(TeamInvite.id).where(TeamInvite.code == code)) is None:
                    break
            else:
                raise HTTPException(500, '邀请码生成失败，请重试')
            db.add(TeamInvite(team_id=team_id, code=code, expires_at=expires_at))
            codes.append(code)
        write_audit(db, actor_id=user.id, action='team.invite', result='success',
                    target=f'team:{team_id}', after={'count': len(codes)})
        db.commit()
        return {'code': 0, 'message': f'已生成 {len(codes)} 个邀请码',
                'data': {'codes': [{'code': x, 'expires_at': expires_at} for x in codes],
                         'team_size': team_size, 'member_count': member_count}}


@router.post('/{contest_id}/join')
def join_by_code(contest_id: int, body: JoinByCode, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        c = db.get(Competition, contest_id)
        if c is None:
            raise HTTPException(404, '比赛不存在')
        if c.team_mode == 'solo':
            raise HTTPException(409, '单人赛不支持组队')
        invite = db.scalar(select(TeamInvite).where(TeamInvite.code == body.code))
        if invite is None:
            raise HTTPException(404, '邀请码无效')
        team = db.get(Team, invite.team_id)
        if team is None or team.competition_id != contest_id:
            raise HTTPException(404, '邀请码无效')
        if invite.used_by is not None:
            raise HTTPException(409, '邀请码已被使用')
        if invite.expires_at is not None and invite.expires_at < utcnow():
            raise HTTPException(410, '邀请码已过期')
        if has_competition_permission(db, contest_id, user.id):
            raise HTTPException(409, '本场赛事的管理人员不能参赛')
        if _team_of_user(db, contest_id, user.id) is not None:
            raise HTTPException(409, '你已在本场赛事中有队伍')
        team_size = max(2, c.team_size)
        member_count = db.scalar(select(func.count()).select_from(TeamMember).where(TeamMember.team_id == team.id)) or 0
        if member_count >= team_size:
            raise HTTPException(409, '队伍人数已满')
        db.add(TeamMember(team_id=team.id, user_id=user.id, competition_id=contest_id, member_role='member', joined_at=utcnow()))
        invite.used_by = user.id
        invite.used_at = utcnow()
        write_audit(db, actor_id=user.id, action='team.join', result='success',
                    target=f'team:{team.id}', after={'code': body.code})
        db.commit()
        return {'code': 0, 'message': '加入成功', 'data': {'team_id': team.id, 'team_name': team.name}}


@router.post('/{contest_id}/teams/{team_id}/leave')
def leave_team(contest_id: int, team_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        team = _team_resource_or_403(db, contest_id, team_id, user.id, action='team.leave')
        member = db.get(TeamMember, (team_id, user.id))
        if member is None:
            raise HTTPException(404, '你不在该队伍中')
        members = db.scalars(select(TeamMember).where(TeamMember.team_id == team_id)).all()
        if member.member_role == 'captain' and len(members) > 1:
            # 队长退出 = 解散整个队伍
            db.execute(delete(TeamMember).where(TeamMember.team_id == team_id))
            db.execute(delete(TeamInvite).where(TeamInvite.team_id == team_id))
            db.delete(team)
            write_audit(db, actor_id=user.id, action='team.dissolve', result='success', target=f'team:{team_id}')
            db.commit()
            return {'code': 0, 'message': '已解散队伍', 'data': {'dissolved': True}}
        if len(members) == 1:
            db.execute(delete(TeamInvite).where(TeamInvite.team_id == team_id))
            db.delete(member)
            db.delete(team)
        else:
            db.delete(member)
        write_audit(db, actor_id=user.id, action='team.leave', result='success', target=f'team:{team_id}')
        db.commit()
        return {'code': 0, 'message': '已退出队伍', 'data': None}


# ------------------------------------------------------------------ 本场名单管理
@router.get('/{contest_id}/participants')
def list_participants(contest_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_competition_permission(db, contest_id, user.id, action='contest.participants.list')
        rows = db.execute(
            select(TeamMember, Team, User.username)
            .join(Team, Team.id == TeamMember.team_id)
            .join(User, User.id == TeamMember.user_id)
            .where(Team.competition_id == contest_id)
            .order_by(TeamMember.joined_at, TeamMember.user_id)
        ).all()
        data = [{
            'number': i, 'user_id': tm.user_id, 'username': username,
            'team_id': team.id, 'team_name': team.name,
            'member_role': tm.member_role, 'status': team.status,
        } for i, (tm, team, username) in enumerate(rows, 1)]
        return {'code': 0, 'message': '获取成功', 'data': data}


@router.post('/{contest_id}/participants')
def add_participant(contest_id: int, body: ParticipantAdd, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_competition_permission(db, contest_id, user.id, action='contest.participants.add')
        target = db.scalar(select(User).where(User.username == body.username.strip()))
        if target is None:
            raise HTTPException(404, '用户不存在')
        if _team_of_user(db, contest_id, target.id) is not None:
            raise HTTPException(409, '该用户已在本场名单中')
        team = Team(competition_id=contest_id, name=target.username, status='active')
        db.add(team)
        db.flush()
        db.add(TeamMember(team_id=team.id, user_id=target.id, competition_id=contest_id, member_role='captain', joined_at=utcnow()))
        write_audit(db, actor_id=user.id, action='contest.participants.add', result='success',
                    target=f'competition:{contest_id}', after={'username': target.username})
        db.commit()
        return {'code': 0, 'message': '已加入名单', 'data': {'user_id': target.id, 'username': target.username}}


@router.delete('/{contest_id}/participants/{user_id}')
def remove_participant(contest_id: int, user_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_competition_permission(db, contest_id, user.id, action='contest.participants.remove')
        team = _team_of_user(db, contest_id, user_id)
        if team is None:
            raise HTTPException(404, '该用户不在本场名单中')
        db.execute(delete(TeamMember).where(TeamMember.team_id == team.id, TeamMember.user_id == user_id))
        if not db.scalars(select(TeamMember).where(TeamMember.team_id == team.id)).all():
            db.delete(team)
        write_audit(db, actor_id=user.id, action='contest.participants.remove', result='success',
                    target=f'competition:{contest_id}', before={'user_id': user_id})
        db.commit()
        return {'code': 0, 'message': '已移出名单', 'data': None}


@router.patch('/{contest_id}/participants/{user_id}/status')
def participant_status(contest_id: int, user_id: int, body: ParticipantStatus, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_competition_permission(db, contest_id, user.id, action='contest.participants.status')
        team = _team_of_user(db, contest_id, user_id)
        if team is None:
            raise HTTPException(404, '该用户不在本场名单中')
        before = team.status
        team.status = body.status
        write_audit(db, actor_id=user.id, action='contest.participants.status', result='success',
                    target=f'competition:{contest_id}', before={'status': before}, after={'status': body.status})
        db.commit()
        return {'code': 0, 'message': '已更新状态', 'data': {'status': body.status}}


# ------------------------------------------------------------------ 队伍列表 / 状态（本场管理员）
@router.get('/{contest_id}/teams')
def list_teams(contest_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_competition_permission(db, contest_id, user.id, action='contest.teams.list')
        teams = db.scalars(select(Team).where(Team.competition_id == contest_id).order_by(Team.id)).all()
        data = []
        for i, team in enumerate(teams, 1):
            rows = db.execute(
                select(TeamMember, User.username)
                .join(User, User.id == TeamMember.user_id)
                .where(TeamMember.team_id == team.id)
                .order_by(TeamMember.joined_at, TeamMember.user_id)
            ).all()
            members = [{'user_id': tm.user_id, 'username': username, 'member_role': tm.member_role}
                       for tm, username in rows]
            data.append({'number': i, 'id': team.id, 'name': team.name,
                         'status': team.status, 'members': members})
        return {'code': 0, 'message': '获取成功', 'data': data}


@router.patch('/{contest_id}/teams/{team_id}/status')
def team_status(contest_id: int, team_id: int, body: ParticipantStatus, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_competition_permission(db, contest_id, user.id, action='contest.teams.status')
        team = db.get(Team, team_id)
        if team is None or team.competition_id != contest_id:
            raise HTTPException(404, '队伍不存在')
        before = team.status
        team.status = body.status
        write_audit(db, actor_id=user.id, action='contest.teams.status', result='success',
                    target=f'team:{team_id}', before={'status': before}, after={'status': body.status})
        db.commit()
        return {'code': 0, 'message': '已更新状态', 'data': {'status': body.status}}


# ------------------------------------------------------------------ 队伍 / 提交详情（跨队伍越权在此拦截）
@router.get('/{contest_id}/teams/{team_id}')
def team_detail(contest_id: int, team_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        c = db.get(Competition, contest_id)
        if c is None:
            raise HTTPException(404, '比赛不存在')
        team = _team_resource_or_403(db, contest_id, team_id, user.id, action='team.get')
        rows = db.execute(
            select(TeamMember, User.username)
            .join(User, User.id == TeamMember.user_id)
            .where(TeamMember.team_id == team_id)
            .order_by(TeamMember.joined_at)
        ).all()
        members = [{'user_id': tm.user_id, 'username': username, 'member_role': tm.member_role}
                   for tm, username in rows]
        return {'code': 0, 'message': '获取成功', 'data': {
            'id': team.id, 'name': team.name, 'status': team.status, 'members': members}}


@router.get('/{contest_id}/submissions/{submission_id}')
def submission_detail(contest_id: int, submission_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        sub = db.get(Submission, submission_id)
        if sub is None or sub.competition_id != contest_id:
            raise HTTPException(404, '提交记录不存在')
        _team_resource_or_403(db, contest_id, sub.team_id, user.id, action='submission.get')
        return {'code': 0, 'message': '获取成功', 'data': {
            'id': sub.id, 'challenge_id': sub.challenge_id, 'team_id': sub.team_id,
            'is_correct': sub.is_correct, 'submitted_flag': sub.submitted_flag, 'created_at': sub.created_at}}
