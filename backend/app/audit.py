"""操作审计：把敏感操作与越权拒绝写入 `audit_logs`，并提供查询接口。

约定：
- `result_code` 取值 `success` / `denied`。
- 快照经 JSON 序列化并截断；调用方绝不传入密码 / Token / Flag 明文。
"""
import json

from fastapi import Depends
from sqlalchemy import select

from app.models import AuditLog, User

_SNAPSHOT_LIMIT = 2000


def _snapshot(obj) -> str | None:
    if obj is None:
        return None
    if isinstance(obj, (dict, list)):
        text = json.dumps(obj, ensure_ascii=False, default=str)
    else:
        text = str(obj)
    return text[:_SNAPSHOT_LIMIT]


def write(db, *, actor_id: int, action: str, result: str = 'success',
          target: str | None = None, before=None, after=None) -> None:
    """写入一条审计日志。不提交事务，由调用方在业务提交时一并 commit。"""
    db.add(AuditLog(
        actor_id=actor_id,
        action=action,
        result_code=result,
        target=target,
        before_snapshot=_snapshot(before),
        after_snapshot=_snapshot(after),
    ))


def install(app, sessions, current_user):
    from app.rbac import AUDIT_VIEW, require_permission

    @app.get('/api/audit-logs')
    def list_audit_logs(limit: int = 100, user=Depends(current_user)):
        with sessions() as db:
            require_permission(db, user.id, AUDIT_VIEW, action='audit.list')
            limit = max(1, min(limit, 500))
            rows = db.execute(
                select(AuditLog, User.username)
                .join(User, User.id == AuditLog.actor_id)
                .order_by(AuditLog.id.desc())
                .limit(limit)
            ).all()
            return {'code': 0, 'message': '获取成功', 'data': [
                {
                    'id': log.id,
                    'actor': {'id': log.actor_id, 'username': username},
                    'action': log.action,
                    'result': log.result_code,
                    'target': log.target,
                    'before_snapshot': log.before_snapshot,
                    'after_snapshot': log.after_snapshot,
                    'created_at': log.created_at,
                }
                for log, username in rows
            ]}
