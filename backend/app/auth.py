"""认证：注册 / 登录 / 当前用户 / 退出。"""
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.audit import write as write_audit
from app.deps import current_user
from app.models import Role, User, UserRole, utcnow
from app.rbac import user_permission_codes
from app.schemas import LoginRequest, RegisterRequest
from app.security import create_token, hash_password, verify_password

router = APIRouter(prefix='/api/auth', tags=['auth'])

COOKIE = 'cyber_token'
LOGIN_FAILED_MSG = '账号或密码有误，或账号已停用'


def _public_user(u: User) -> dict:
    return {'id': u.id, 'username': u.username, 'status': u.status}


@router.post('/register')
def register(body: RegisterRequest, request: Request):
    with request.app.state.sessions() as db:
        username = body.username.strip()
        if not username:
            raise HTTPException(422, '用户名不能为空')
        if db.scalar(select(User).where(User.username == username)):
            # 沿用课件约定：重名 HTTP 200 + code 1001
            return JSONResponse(status_code=200, content={'code': 1001, 'message': '用户名已存在', 'data': None})
        user = User(username=username, password_hash=hash_password(body.password))
        db.add(user)
        db.flush()
        player = db.scalar(select(Role).where(Role.code == 'player'))
        if player:
            db.add(UserRole(user_id=user.id, role_id=player.id, competition_id=0))
        write_audit(db, actor_id=user.id, action='auth.register', result='success',
                    target=f'user:{user.id}', after={'username': username})
        db.commit()
        return {'code': 0, 'message': '注册成功', 'data': {'id': user.id, 'username': user.username}}


@router.post('/login')
def login(body: LoginRequest, request: Request, response: Response):
    with request.app.state.sessions() as db:
        user = db.scalar(select(User).where(User.username == body.username.strip()))
        if user is None:
            raise HTTPException(401, LOGIN_FAILED_MSG)
        if user.status == 'ban' or (user.expires_at is not None and user.expires_at < utcnow()) \
                or not verify_password(body.password, user.password_hash):
            write_audit(db, actor_id=user.id, action='auth.login', result='denied', target=f'user:{user.id}')
            db.commit()
            raise HTTPException(401, LOGIN_FAILED_MSG)
        token = create_token(user.id, user.token_version or 0, request.app.state.session_key)
        write_audit(db, actor_id=user.id, action='auth.login', result='success', target=f'user:{user.id}')
        db.commit()
        response.set_cookie(COOKIE, token, httponly=True, samesite='lax', max_age=28800)
        return {'code': 0, 'message': '登录成功', 'data': {'token': token, 'user': _public_user(user)}}


@router.get('/me')
def me(request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        u = db.get(User, user.id)
        perms = sorted(user_permission_codes(db, u.id))
        role_rows = db.execute(
            select(Role.id, Role.code, Role.name)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == u.id, UserRole.competition_id == 0)
        ).all()
        roles = [{'id': r[0], 'code': r[1], 'name': r[2]} for r in role_rows]
        return {'code': 0, 'message': '获取成功', 'data': {
            'id': u.id, 'username': u.username, 'status': u.status,
            'permissions': perms, 'roles': roles,
        }}


@router.post('/logout')
def logout(request: Request, response: Response, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        u = db.get(User, user.id)
        u.token_version = (u.token_version or 0) + 1
        write_audit(db, actor_id=u.id, action='auth.logout', result='success', target=f'user:{u.id}')
        db.commit()
    response.delete_cookie(COOKIE)
    return {'code': 0, 'message': '已退出登录', 'data': None}
