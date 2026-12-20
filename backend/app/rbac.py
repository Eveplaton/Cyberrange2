"""角色权限（RBAC）：全平台权限与赛事级权限的统一判定，越权拒绝落审计。"""
from fastapi import HTTPException
from sqlalchemy import select

from app.models import Competition, Permission, Role, RolePermission, Team, TeamMember, UserRole

USER_MANAGE = 'user:manage'
ROLE_MANAGE = 'role:manage'
CONTEST_MANAGE = 'contest:manage'
AUDIT_VIEW = 'audit:view'
COMPETITION_PREFIX = 'competition:manage:'

GLOBAL_PERMISSIONS = [
    (USER_MANAGE, '管理用户'),
    (ROLE_MANAGE, '管理角色'),
    (CONTEST_MANAGE, '管理赛事'),
    (AUDIT_VIEW, '查看操作审计'),
]


def competition_id_of_permission(code: str) -> int | None:
    if not code.startswith(COMPETITION_PREFIX):
        return None
    try:
        return int(code[len(COMPETITION_PREFIX):])
    except ValueError:
        return None


def ensure_global_permissions(db) -> dict[str, Permission]:
    perms: dict[str, Permission] = {}
    for code, name in GLOBAL_PERMISSIONS:
        p = db.scalar(select(Permission).where(Permission.code == code))
        if not p:
            p = Permission(code=code, name=name)
            db.add(p)
            db.flush()
        perms[code] = p
    return perms


def ensure_competition_permission(db, contest: Competition) -> Permission:
    code = f'{COMPETITION_PREFIX}{contest.id}'
    name = f'管理赛事 · {contest.title}'
    p = db.scalar(select(Permission).where(Permission.code == code))
    if not p:
        p = Permission(code=code, name=name)
        db.add(p)
        db.flush()
    elif p.name != name:
        p.name = name
    return p


def ensure_admin_permissions(db) -> None:
    admin_role = db.scalar(select(Role).where(Role.code == 'admin'))
    if not admin_role:
        return
    perms = ensure_global_permissions(db)
    for p in perms.values():
        if not db.get(RolePermission, (admin_role.id, p.id)):
            db.add(RolePermission(role_id=admin_role.id, permission_id=p.id))


def user_permission_codes(db, user_id: int) -> set[str]:
    """三表关联查用户全部权限 code（只看全局角色 competition_id=0）。"""
    rows = db.scalars(
        select(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .join(UserRole, UserRole.role_id == RolePermission.role_id)
        .where(UserRole.user_id == user_id, UserRole.competition_id == 0)
    ).all()
    return set(rows)


def has_permission(db, user_id: int, *allowed_codes: str) -> bool:
    codes = user_permission_codes(db, user_id)
    return any(code in codes for code in allowed_codes)


def require_permission(db, user_id: int, *allowed_codes: str, action: str | None = None) -> set[str]:
    """无权限时落审计并抛 403；通过则返回权限集合。"""
    codes = user_permission_codes(db, user_id)
    if not any(code in codes for code in allowed_codes):
        from app.audit import write as write_audit  # 延迟导入避免循环依赖
        write_audit(db, actor_id=user_id, action=action or 'permission.denied',
                    result='denied', target='|'.join(allowed_codes))
        db.commit()  # 越权拒绝必须落库，不能随异常回滚
        raise HTTPException(403, '当前账号没有执行此操作的权限')
    return codes


def has_competition_permission(db, competition_id: int, user_id: int) -> bool:
    if has_permission(db, user_id, CONTEST_MANAGE):
        return True
    return has_permission(db, user_id, f'{COMPETITION_PREFIX}{competition_id}')


def require_competition_permission(db, competition_id: int, user_id: int,
                                   action: str | None = None) -> None:
    if not db.get(Competition, competition_id):
        raise HTTPException(404, '比赛不存在')
    if not has_competition_permission(db, competition_id, user_id):
        from app.audit import write as write_audit
        write_audit(db, actor_id=user_id, action=action or 'competition.denied',
                    result='denied', target=f'competition:{competition_id}')
        db.commit()
        raise HTTPException(403, '当前账号没有本场赛事的管理权限')


def user_registered_competition_ids(db, user_id: int) -> set[int]:
    """用户已报名（在某队中）的比赛编号集合。"""
    rows = db.scalars(
        select(Team.competition_id)
        .join(TeamMember, TeamMember.team_id == Team.id)
        .where(TeamMember.user_id == user_id)
    ).all()
    return set(rows)
