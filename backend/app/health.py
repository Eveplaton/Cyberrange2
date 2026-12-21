"""健康检查：真实探测数据库连通性。"""
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.config import settings

router = APIRouter(tags=['health'])


@router.get('/health')
def health(request: Request):
    db_ok = True
    try:
        with request.app.state.sessions() as db:
            db.execute(text('SELECT 1'))
    except Exception:
        db_ok = False
    status = 'ok' if db_ok else 'degraded'
    body = {'code': 0 if db_ok else 503, 'message': status,
            'data': {'status': status, 'database': 'ok' if db_ok else 'down',
                     'provider': settings.provider,
                     'base_target_url': f'http://{settings.target_host}:8080/',
                     'docker_network': settings.docker_network}}
    return JSONResponse(status_code=200 if db_ok else 503, content=body)
