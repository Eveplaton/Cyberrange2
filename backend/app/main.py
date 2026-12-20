"""应用工厂：建表、装配状态、统一错误响应、挂载路由。"""
import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app import announcements, writeups
from app import audit, auth, challenges, contests, exports, health, instances, roles, scoring, users
from app.config import settings
from app.db import SessionLocal, init_db

logger = logging.getLogger('cyber-range')


def _validation_message(exc: RequestValidationError) -> str:
    missing = []
    for err in exc.errors():
        loc = '.'.join(str(x) for x in err.get('loc', []))
        missing.append(loc)
    return '参数校验失败，缺失或非法字段：' + ', '.join(missing)


def create_app() -> FastAPI:
    if not settings.session_key or len(settings.session_key) < 32:
        raise RuntimeError(
            '未配置 SESSION_KEY：请设置环境变量 SESSION_KEY 为至少 32 字节的随机串（如 `openssl rand -hex 32`），且 seed 后不要更改')
    init_db()
    app = FastAPI(title='Cyber Range', docs_url='/docs', openapi_url='/openapi.json')
    app.state.session_key = settings.session_key
    app.state.sessions = SessionLocal

    @app.exception_handler(HTTPException)
    async def _http_exc(request: Request, exc: HTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={'code': exc.status_code, 'message': exc.detail, 'data': None})

    @app.exception_handler(RequestValidationError)
    async def _validation_exc(request: Request, exc: RequestValidationError):
        return JSONResponse(status_code=422, content={'code': 422, 'message': _validation_message(exc), 'data': None})

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        logger.exception('unhandled error on %s %s', request.method, request.url.path)
        return JSONResponse(status_code=500, content={'code': 500, 'message': '服务器内部错误', 'data': None})

    app.include_router(auth.router)
    app.include_router(users.router)
    app.include_router(roles.router)
    app.include_router(contests.router)
    app.include_router(challenges.router)
    app.include_router(challenges.dl_router)
    app.include_router(scoring.scoreboard_router)
    app.include_router(instances.router)
    app.include_router(instances.detail_router)
    app.include_router(announcements.router)
    app.include_router(writeups.router)
    app.include_router(health.router)
    app.include_router(audit.router)
    app.include_router(exports.router)
    return app
