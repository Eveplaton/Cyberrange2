"""uvicorn 入口：`uvicorn app.server:factory --factory`。启动时幂等 seed。"""
from app.main import create_app
from app.seed import seed


def factory():
    app = create_app()
    seed()
    return app
