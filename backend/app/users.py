"""用户管理：列表/搜索、创建、停用启用、重置密码、分配角色、删除。"""
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy import delete, select, update

from app.audit import write as write_audit
from app.deps import current_user
from app.models import (
    AuditLog,
    Instance,
    Permission,
    Role,
    RolePermission,
    Submission,
    TeamInvite,
    TeamMember,
    User,
    UserRole,
    Writeup,
    utcnow,
)
from app.rbac import ROLE_MANAGE, USER_MANAGE, require_permission
from app.schemas import AssignRoles, ImportUsers, ResetPassword, StatusUpdate, UserCreate
from app.security import hash_password

router = APIRouter(prefix='/api/users', tags=['users'])


def _public(u: User) -> dict:
    return {'id': u.id, 'username': u.username, 'status': u.status, 'expires_at': u.expires_at, 'created_at': u.created_at}


@router.get('')
def list_users(q: str = '', request: Request = None, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_permission(db, user.id, USER_MANAGE, action='user.list')
        stmt = select(User).order_by(User.id)
        if q:
            stmt = stmt.where(User.username.like(f'%{q}%'))
        rows = db.scalars(stmt).all()
        return {'code': 0, 'message': '获取成功', 'data': [_public(u) for u in rows]}


@router.post('')
def create_user(body: UserCreate, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_permission(db, user.id, USER_MANAGE, action='user.create')
        username = body.username.strip()
        if db.scalar(select(User).where(User.username == username)):
            return JSONResponse(status_code=200, content={'code': 1001, 'message': '用户名已存在', 'data': None})
        new_user = User(username=username, password_hash=hash_password(body.password))
        db.add(new_user)
        db.flush()
        write_audit(db, actor_id=user.id, action='user.create', result='success',
                    target=f'user:{new_user.id}', after={'username': username})
        db.commit()
        return {'code': 0, 'message': '创建成功', 'data': _public(new_user)}


@router.post('/import')
def import_users(body: ImportUsers, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_permission(db, user.id, USER_MANAGE, action='user.import')
        existing = set(db.scalars(select(User.username)).all())
        seen: set[str] = set()
        created: list[dict] = []
        failed: list[dict] = []
        for u in body.users:
            username = u.username.strip()
            if not username:
                failed.append({'username': '', 'reason': '用户名不能为空'})
                continue
            if not u.password:
                failed.append({'username': username, 'reason': '密码不能为空'})
                continue
            if username in existing or username in seen:
                failed.append({'username': username, 'reason': '用户名已存在'})
                continue
            seen.add(username)
            new_user = User(username=username, password_hash=hash_password(u.password), expires_at=u.expires_at)
            db.add(new_user)
            db.flush()
            created.append({'id': new_user.id, 'username': username, 'expires_at': u.expires_at})
        write_audit(db, actor_id=user.id, action='user.import', result='success',
                    after={'created': len(created), 'failed': len(failed)})
        db.commit()
        return {'code': 0, 'message': '导入完成', 'data': {
            'success_count': len(created), 'failed': failed, 'created': created}}


@router.patch('/{user_id}/status')
def update_status(user_id: int, body: StatusUpdate, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_permission(db, user.id, USER_MANAGE, action='user.status')
        target = db.get(User, user_id)
        if target is None:
            raise HTTPException(404, '用户不存在')
        if target.username == 'admin' and body.status == 'ban':
            raise HTTPException(409, '不能停用内置管理员')
        before = {'status': target.status}
        target.status = body.status
        target.token_version = (target.token_version or 0) + 1  # 停用/启用均使旧 Token 失效
        write_audit(db, actor_id=user.id, action='user.status', result='success',
                    target=f'user:{user_id}', before=before, after={'status': body.status})
        db.commit()
        return {'code': 0, 'message': '更新成功', 'data': _public(target)}


@router.post('/{user_id}/reset-password')
def reset_password(user_id: int, body: ResetPassword, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_permission(db, user.id, USER_MANAGE, action='user.reset_password')
        target = db.get(User, user_id)
        if target is None:
            raise HTTPException(404, '用户不存在')
        target.password_hash = hash_password(body.password)
        target.token_version = (target.token_version or 0) + 1
        write_audit(db, actor_id=user.id, action='user.reset_password', result='success', target=f'user:{user_id}')
        db.commit()
        return {'code': 0, 'message': '密码已重置', 'data': None}


@router.get('/{user_id}/roles')
def get_user_roles(user_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_permission(db, user.id, ROLE_MANAGE, action='user.roles.get')
        if db.get(User, user_id) is None:
            raise HTTPException(404, '用户不存在')
        role_ids = [r for (r,) in db.execute(
            select(UserRole.role_id).where(UserRole.user_id == user_id, UserRole.competition_id == 0)).all()]
        return {'code': 0, 'message': '获取成功', 'data': {'role_ids': role_ids}}


@router.put('/{user_id}/roles')
def assign_roles(user_id: int, body: AssignRoles, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_permission(db, user.id, ROLE_MANAGE, action='user.assign_roles')
        target = db.get(User, user_id)
        if target is None:
            raise HTTPException(404, '用户不存在')
        admin_role = db.scalar(select(Role).where(Role.code == 'admin'))
        if target.username == 'admin' and admin_role is not None and admin_role.id not in body.role_ids:
            raise HTTPException(409, '不能移除内置管理员的角色')

        # 写入前校验：角色必须存在；带本场管理权限的角色不能分配给已报名该场的选手
        for role_id in body.role_ids:
            if db.get(Role, role_id) is None:
                raise HTTPException(400, '角色不存在')
        joined = set(db.scalars(select(TeamMember.competition_id).where(TeamMember.user_id == user_id)).all())
        if body.role_ids and joined:
            codes = set(db.scalars(
                select(Permission.code)
                .join(RolePermission, RolePermission.permission_id == Permission.id)
                .where(RolePermission.role_id.in_(body.role_ids))).all())
            for code in codes:
                if code.startswith('competition:manage:'):
                    try:
                        cid = int(code.rsplit(':', 1)[-1])
                    except ValueError:
                        continue
                    if cid in joined:
                        raise HTTPException(409, '该用户已报名本场比赛，不能分配本场管理角色')

        before = [r for (r,) in db.execute(
            select(UserRole.role_id).where(UserRole.user_id == user_id, UserRole.competition_id == 0)).all()]
        try:
            db.execute(delete(UserRole).where(UserRole.user_id == user_id, UserRole.competition_id == 0))
            for role_id in body.role_ids:
                db.add(UserRole(user_id=user_id, role_id=role_id, competition_id=0,
                                granted_by=user.id, granted_at=utcnow()))
            write_audit(db, actor_id=user.id, action='user.assign_roles', result='success',
                        target=f'user:{user_id}', before={'role_ids': before}, after={'role_ids': body.role_ids})
            db.commit()
        except Exception:
            db.rollback()
            raise
        return {'code': 0, 'message': '已更新角色', 'data': None}


@router.delete('/{user_id}')
def delete_user(user_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_permission(db, user.id, USER_MANAGE, action='user.delete')
        target = db.get(User, user_id)
        if target is None:
            raise HTTPException(404, '用户不存在')
        if target.username == 'admin':
            raise HTTPException(409, '不能删除内置管理员')
        # 级联清理关联记录 / 置空可空外键
        db.execute(delete(UserRole).where(UserRole.user_id == user_id))
        db.execute(update(UserRole).where(UserRole.granted_by == user_id).values(granted_by=None))
        db.execute(delete(TeamMember).where(TeamMember.user_id == user_id))
        db.execute(update(TeamInvite).where(TeamInvite.used_by == user_id).values(used_by=None, used_at=None))
        db.execute(delete(Submission).where(Submission.user_id == user_id))
        db.execute(delete(AuditLog).where(AuditLog.actor_id == user_id))
        db.execute(update(Writeup).where(Writeup.user_id == user_id).values(user_id=None))
        db.execute(update(Instance).where(Instance.started_by == user_id).values(started_by=None))
        write_audit(db, actor_id=user.id, action='user.delete', result='success',
                    target=f'user:{user_id}', before={'username': target.username})
        db.delete(target)
        db.commit()
        return {'code': 0, 'message': '已删除', 'data': None}
