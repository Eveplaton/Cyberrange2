"""动态实例（fake 提供器）与跨队 flag 反作弊。"""
import secrets as _secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select, update

from app.audit import write as write_audit
from app.config import settings
from app.contests import _team_of_user as _player_team, _team_resource_or_403
from app.deps import current_user
from app.models import (
    Challenge,
    ChallengeImage,
    ChallengeImagePort,
    Competition,
    ContainerPortMapping,
    Instance,
    InstanceContainer,
    TeamMember,
    User,
    utcnow,
)
from app.rbac import require_competition_permission
from app.security import decrypt_flag, encrypt_flag

router = APIRouter(prefix='/api/contests/{contest_id}/challenges/{challenge_id}', tags=['instances'])
detail_router = APIRouter(prefix='/api/contests/{contest_id}', tags=['instances'])


def _fake_start(db, instance, challenge, team) -> str:
    """fake 提供器：创建容器与端口映射记录，返回访问地址。"""
    images = db.scalars(select(ChallengeImage).where(ChallengeImage.challenge_id == challenge.id)).all()
    host_port = 30000 + (instance.id % 20000)
    access_url = None
    for img in images:
        ic = InstanceContainer(instance_id=instance.id, image_id=img.id,
                               container_id=f'fake-{uuid.uuid4().hex[:12]}',
                               ip_address=f'10.0.{team.id % 250 + 1}.2', status='running')
        db.add(ic)
        db.flush()
        ports = db.scalars(select(ChallengeImagePort).where(ChallengeImagePort.image_id == img.id)).all()
        for p in ports:
            db.add(ContainerPortMapping(instance_container_id=ic.id, container_port=p.container_port,
                                        host_port=host_port, protocol=p.protocol, active_flag=1))
            if access_url is None:
                access_url = f'http://{settings.target_host}:{host_port}/'
            host_port += 1
    instance.status = 'running'
    return access_url or f'http://{settings.target_host}:8080/'  # 无端口模板时回落到基础靶标通道


def _access_url(db, instance) -> str:
    row = db.execute(
        select(ContainerPortMapping.host_port)
        .join(InstanceContainer, InstanceContainer.id == ContainerPortMapping.instance_container_id)
        .where(InstanceContainer.instance_id == instance.id, ContainerPortMapping.active_flag == 1)
        .order_by(ContainerPortMapping.id)
    ).first()
    if row and row[0]:
        return f'http://{settings.target_host}:{row[0]}/'
    return f'http://{settings.target_host}:8080/'


def _instance_view(db, inst, *, reveal_flag: bool) -> dict:
    data = {
        'id': inst.id, 'status': inst.status, 'access_url': _access_url(db, inst),
        'expires_at': inst.expires_at,
    }
    if reveal_flag and inst.dynamic_flag:
        data['dynamic_flag'] = decrypt_flag(inst.dynamic_flag, inst.challenge_id, settings.session_key)
    return data


def _own_instance(db, contest_id, challenge_id, team_id, running_only: bool = True) -> Instance | None:
    stmt = select(Instance).where(
        Instance.competition_id == contest_id, Instance.team_id == team_id,
        Instance.challenge_id == challenge_id)
    if running_only:
        stmt = stmt.where(Instance.status == 'running')
    return db.scalar(stmt.order_by(Instance.id.desc()))


def check_dynamic_submission(db, contest_id, challenge_id, team_id, submitted, session_key) -> tuple[str, int | None]:
    """判动态题：返回 (verdict, owner_team_id)。verdict ∈ correct|incorrect|no_instance|cross_team_flag。"""
    # 1. 反作弊：先查是否是他队的动态 flag
    others = db.scalars(select(Instance).where(
        Instance.competition_id == contest_id, Instance.challenge_id == challenge_id,
        Instance.status == 'running', Instance.team_id != team_id)).all()
    for o in others:
        if o.dynamic_flag and submitted.strip() == decrypt_flag(o.dynamic_flag, challenge_id, session_key).strip():
            return 'cross_team_flag', o.team_id
    # 2. 本队实例
    own = _own_instance(db, contest_id, challenge_id, team_id)
    if own is None:
        return 'no_instance', None
    if submitted.strip() == decrypt_flag(own.dynamic_flag, challenge_id, session_key).strip():
        return 'correct', team_id
    return 'incorrect', None


# ------------------------------------------------------------------ 实例生命周期
@router.post('/instances')
def start_instance(contest_id: int, challenge_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        contest = db.get(Competition, contest_id)
        c = db.get(Challenge, challenge_id)
        if contest is None or c is None or c.competition_id != contest_id:
            raise HTTPException(404, '题目不存在')
        team = _player_team(db, contest_id, user.id)
        if team is None or team.status != 'active':
            raise HTTPException(403, '请先报名并进入参赛区')
        if contest.status != 'running':
            raise HTTPException(409, '比赛当前不可操作')
        if not c.is_dynamic:
            raise HTTPException(400, '该题不是动态靶标')
        if not c.is_published:
            raise HTTPException(404, '题目不存在')
        if _own_instance(db, contest_id, challenge_id, team.id) is not None:
            raise HTTPException(409, '已有运行中的实例')

        inst = Instance(competition_id=contest_id, team_id=team.id, challenge_id=challenge_id,
                        started_by=user.id, status='creating', expires_at=utcnow() + 3600)
        db.add(inst)
        db.flush()
        flag = f'flag{{dyn_{team.id}_{_secrets.token_hex(6)}}}'
        inst.dynamic_flag = encrypt_flag(flag, challenge_id, settings.session_key)
        _fake_start(db, inst, c, team)
        view = _instance_view(db, inst, reveal_flag=True)
        write_audit(db, actor_id=user.id, action='instance.start', result='success',
                    target=f'instance:{inst.id}', after={'challenge_id': challenge_id})
        db.commit()
        return {'code': 0, 'message': '实例已启动', 'data': view}


@router.get('/instance')
def my_instance(contest_id: int, challenge_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        team = _player_team(db, contest_id, user.id)
        if team is None:
            raise HTTPException(403, '请先报名并进入参赛区')
        inst = _own_instance(db, contest_id, challenge_id, team.id, running_only=False)
        if inst is None:
            return {'code': 0, 'message': '获取成功', 'data': None}
        return {'code': 0, 'message': '获取成功', 'data': _instance_view(db, inst, reveal_flag=True)}


@router.delete('/instance')
def stop_instance(contest_id: int, challenge_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        team = _player_team(db, contest_id, user.id)
        if team is None:
            raise HTTPException(403, '请先报名并进入参赛区')
        inst = _own_instance(db, contest_id, challenge_id, team.id)
        if inst is not None:
            inst.status = 'destroyed'
            ic_ids = select(InstanceContainer.id).where(InstanceContainer.instance_id == inst.id)
            db.execute(update(ContainerPortMapping).where(
                ContainerPortMapping.instance_container_id.in_(ic_ids)).values(active_flag=None))
            write_audit(db, actor_id=user.id, action='instance.stop', result='success', target=f'instance:{inst.id}')
            db.commit()
        return {'code': 0, 'message': '实例已停止', 'data': None}


@router.post('/instance/reset')
def reset_instance(contest_id: int, challenge_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        team = _player_team(db, contest_id, user.id)
        if team is None:
            raise HTTPException(403, '请先报名并进入参赛区')
        inst = _own_instance(db, contest_id, challenge_id, team.id)
        if inst is None:
            raise HTTPException(404, '没有运行中的实例')
        flag = f'flag{{dyn_{team.id}_{_secrets.token_hex(6)}}}'
        inst.dynamic_flag = encrypt_flag(flag, challenge_id, settings.session_key)
        view = _instance_view(db, inst, reveal_flag=True)
        write_audit(db, actor_id=user.id, action='instance.reset', result='success', target=f'instance:{inst.id}')
        db.commit()
        return {'code': 0, 'message': '实例已重置', 'data': view}


# ------------------------------------------------------------------ 批量重置（本场管理员）
@detail_router.post('/instances/reset')
def reset_all_instances(contest_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_competition_permission(db, contest_id, user.id, action='instances.reset_all')
        instances = db.scalars(select(Instance).where(
            Instance.competition_id == contest_id, Instance.status == 'running')).all()
        count = 0
        for inst in instances:
            flag = f'flag{{dyn_{inst.team_id}_{_secrets.token_hex(6)}}}'
            inst.dynamic_flag = encrypt_flag(flag, inst.challenge_id, settings.session_key)
            count += 1
        write_audit(db, actor_id=user.id, action='instances.reset_all', result='success',
                    target=f'competition:{contest_id}', after={'count': count})
        db.commit()
        return {'code': 0, 'message': f'已重置 {count} 个实例', 'data': {'count': count}}


# ------------------------------------------------------------------ 实例详情（跨队伍越权在此拦截）
@detail_router.get('/instances/{instance_id}')
def instance_detail(contest_id: int, instance_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        if db.get(Competition, contest_id) is None:
            raise HTTPException(404, '比赛不存在')
        inst = db.get(Instance, instance_id)
        if inst is None or inst.competition_id != contest_id:
            raise HTTPException(404, '实例不存在')
        _team_resource_or_403(db, contest_id, inst.team_id, user.id, action='instance.get')
        reveal = db.get(TeamMember, (inst.team_id, user.id)) is not None
        return {'code': 0, 'message': '获取成功', 'data': _instance_view(db, inst, reveal_flag=reveal)}
