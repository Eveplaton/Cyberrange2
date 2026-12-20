"""角色管理：权限列表、角色查看/新建/删除。"""
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy import delete, select

from app.audit import write as write_audit
from app.deps import current_user
from app.models import Permission, Role, RolePermission, User, UserRole
from app.rbac import ROLE_MANAGE, require_permission
from app.schemas import RoleCreate

router = APIRouter(tags=['roles'])


@router.get('/api/permissions')
def list_permissions(request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        rows = db.scalars(select(Permission).order_by(Permission.id)).all()
        return {'code': 0, 'message': '获取成功', 'data': [
            {'id': p.id, 'code': p.code, 'name': p.name} for p in rows]}


@router.get('/api/roles')
def list_roles(request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        rows = db.scalars(select(Role).order_by(Role.id)).all()
        data = []
        for r in rows:
            perm_ids = [rp.permission_id for rp in db.scalars(
                select(RolePermission).where(RolePermission.role_id == r.id)).all()]
            data.append({'id': r.id, 'code': r.code, 'name': r.name, 'permission_ids': perm_ids})
        return {'code': 0, 'message': '获取成功', 'data': data}


@router.post('/api/roles')
def create_role(body: RoleCreate, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_permission(db, user.id, ROLE_MANAGE, action='role.create')
        if db.scalar(select(Role).where(Role.code == body.code)):
            return JSONResponse(status_code=200, content={'code': 1001, 'message': '角色代码已存在', 'data': None})
        role = Role(code=body.code, name=body.name)
        db.add(role)
        db.flush()
        for pid in body.permission_ids:
            if db.get(Permission, pid) is None:
                raise HTTPException(400, '权限不存在')
            db.add(RolePermission(role_id=role.id, permission_id=pid))
        write_audit(db, actor_id=user.id, action='role.create', result='success',
                    target=f'role:{role.id}', after={'code': body.code, 'name': body.name,
                                                     'permission_ids': body.permission_ids})
        db.commit()
        return {'code': 0, 'message': '创建成功', 'data': {'id': role.id, 'code': role.code, 'name': role.name}}


@router.delete('/api/roles/{role_id}')
def delete_role(role_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_permission(db, user.id, ROLE_MANAGE, action='role.delete')
        role = db.get(Role, role_id)
        if role is None:
            raise HTTPException(404, '角色不存在')
        if role.code in ('admin', 'player'):
            raise HTTPException(409, '内置角色不能删除')
        db.execute(delete(RolePermission).where(RolePermission.role_id == role_id))
        db.execute(delete(UserRole).where(UserRole.role_id == role_id))
        write_audit(db, actor_id=user.id, action='role.delete', result='success',
                    target=f'role:{role_id}', before={'code': role.code})
        db.delete(role)
        db.commit()
        return {'code': 0, 'message': '已删除', 'data': None}
