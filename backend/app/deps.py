"""依赖注入：识别当前登录用户。"""
from fastapi import HTTPException, Request

from app.models import User, utcnow
from app.security import decode_token


def current_user(request: Request) -> User:
    """从 Cookie 或 Authorization: Bearer 取 JWT 并查出当前用户；失效/停用抛 401。"""
    token = request.cookies.get('cyber_token', '')
    if not token:
        auth_header = request.headers.get('Authorization', '')
        if auth_header.lower().startswith('bearer '):
            token = auth_header[7:].strip()
    if not token:
        raise HTTPException(401, '未登录')
    decoded = decode_token(token, request.app.state.session_key)
    if decoded is None:
        raise HTTPException(401, '登录已失效')
    user_id, token_version = decoded
    with request.app.state.sessions() as db:
        user = db.get(User, user_id)
        if not user or user.status == 'ban' or (user.expires_at is not None and user.expires_at < utcnow()):
            raise HTTPException(401, '账号不可用')
        if (user.token_version or 0) != token_version:
            raise HTTPException(401, '登录已失效')
        return user
