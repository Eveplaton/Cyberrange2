"""部署编排静态校验：compose 服务名/端口/持久化、nginx 反向代理指向。"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_compose_db_and_backend_consistent():
    compose = (ROOT / 'docker-compose.yml').read_text(encoding='utf-8')
    for svc in ('db:', 'backend:', 'web:'):
        assert svc in compose
    # 应用连接的数据库服务名/端口与 db 服务一致（db:5432）
    assert 'postgresql+psycopg://cyberrange:cyberrange@db:5432/cyberrange' in compose
    # 数据库持久化卷
    assert 'pgdata:/var/lib/postgresql/data' in compose
    assert 'pgdata:' in compose
    # 后端镜像上下文与 Dockerfile 存在，依赖含 PostgreSQL 驱动
    assert (ROOT / 'backend' / 'Dockerfile').exists()
    assert 'psycopg' in (ROOT / 'backend' / 'requirements.txt').read_text(encoding='utf-8')


def test_nginx_proxies_to_backend():
    nginx = (ROOT / 'deploy' / 'nginx.conf').read_text(encoding='utf-8')
    # 反向代理转发地址指向对应的应用服务（backend:8000）
    assert 'proxy_pass http://backend:8000;' in nginx
    assert 'location /api/' in nginx
    assert 'location /e/' in nginx
    assert 'try_files $uri $uri/ /index.html;' in nginx
    # nginx 与前端静态目录在编排中挂载
    compose = (ROOT / 'docker-compose.yml').read_text(encoding='utf-8')
    assert './deploy/nginx.conf:/etc/nginx/conf.d/default.conf' in compose
    assert './dist:/usr/share/nginx/html' in compose
