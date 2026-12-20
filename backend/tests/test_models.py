"""23 张表建表与关键列检查（对齐 cyber_range_simple_oracle_v5.sql）。"""
from app.db import Base
from app.models import (
    Announcement,
    AuditLog,
    BloodRule,
    Challenge,
    ChallengeAttachment,
    ChallengeImage,
    ChallengeImagePort,
    CheatLog,
    Competition,
    ContainerPortMapping,
    Instance,
    InstanceContainer,
    Permission,
    Role,
    RolePermission,
    ScoreLedger,
    Submission,
    Team,
    TeamInvite,
    TeamMember,
    User,
    UserRole,
    Writeup,
)

EXPECTED_TABLES = {
    'users', 'roles', 'permissions', 'user_roles', 'role_permissions',
    'competitions', 'blood_rules', 'teams', 'team_members', 'team_invites',
    'audit_logs', 'announcements', 'challenges', 'challenge_attachments',
    'challenge_images', 'challenge_image_ports', 'writeups', 'instances',
    'instance_containers', 'container_port_mappings', 'submissions',
    'cheat_logs', 'score_ledger',
}


def _cols(model) -> set[str]:
    return {c.name for c in model.__table__.columns}


def test_all_23_tables_registered():
    assert EXPECTED_TABLES <= set(Base.metadata.tables)


def test_rbac_tables_columns():
    assert {'id', 'username', 'password_hash', 'status', 'token_version', 'expires_at', 'created_at'} <= _cols(User)
    assert {'id', 'code', 'name'} <= _cols(Role)
    assert {'id', 'code', 'name'} <= _cols(Permission)
    assert {'user_id', 'role_id', 'competition_id', 'granted_by', 'granted_at'} <= _cols(UserRole)
    assert {'role_id', 'permission_id'} <= _cols(RolePermission)


def test_competition_and_team_columns():
    assert {'id', 'title', 'start_at', 'end_at', 'status', 'is_dark_mode', 'dark_mode_ledger_id', 'timeout_minutes', 'timeout_rate', 'team_mode'} <= _cols(Competition)
    assert {'id', 'competition_id', 'rank_start', 'rank_end', 'bonus_type', 'bonus_value'} <= _cols(BloodRule)
    assert {'id', 'competition_id', 'name', 'status'} <= _cols(Team)
    assert {'team_id', 'user_id', 'member_role', 'joined_at'} <= _cols(TeamMember)
    assert {'id', 'team_id', 'code', 'expires_at', 'used_by', 'used_at'} <= _cols(TeamInvite)


def test_challenge_and_solve_columns():
    assert {'id', 'competition_id', 'title', 'category', 'difficulty', 'is_dynamic',
            'static_flag', 'initial_score', 'decay_step', 'low_rate', 'flag_check_mode',
            'is_published'} <= _cols(Challenge)
    assert {'id', 'challenge_id', 'file_name', 'file_url', 'file_size', 'file_hash'} <= _cols(ChallengeAttachment)
    assert {'id', 'challenge_id', 'docker_image', 'flag_env_name'} <= _cols(ChallengeImage)
    assert {'id', 'image_id', 'container_port', 'protocol'} <= _cols(ChallengeImagePort)
    assert {'id', 'competition_id', 'challenge_id', 'team_id', 'user_id', 'title', 'content'} <= _cols(Writeup)


def test_instance_and_submission_columns():
    assert {'id', 'competition_id', 'team_id', 'challenge_id', 'dynamic_flag', 'status', 'expires_at'} <= _cols(Instance)
    assert {'id', 'instance_id', 'image_id', 'container_id', 'status'} <= _cols(InstanceContainer)
    assert {'id', 'instance_container_id', 'container_port', 'host_port', 'protocol', 'active_flag'} <= _cols(ContainerPortMapping)
    assert {'id', 'competition_id', 'team_id', 'user_id', 'challenge_id', 'submitted_flag', 'is_correct'} <= _cols(Submission)
    assert {'id', 'competition_id', 'submitter_team_id', 'owner_team_id', 'challenge_id',
            'submission_id', 'cheat_type', 'action_taken'} <= _cols(CheatLog)
    assert {'id', 'competition_id', 'team_id', 'challenge_id', 'score_type', 'points',
            'blood_rank', 'idem_key', 'reason'} <= _cols(ScoreLedger)


def test_audit_and_announcement_columns():
    assert {'id', 'actor_id', 'action', 'result_code', 'target', 'before_snapshot', 'after_snapshot'} <= _cols(AuditLog)
    assert {'id', 'competition_id', 'title', 'content'} <= _cols(Announcement)
