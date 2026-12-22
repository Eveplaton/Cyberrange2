"""Pydantic 请求/响应模型。"""
from typing import Literal

from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class UserCreate(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class ImportUser(BaseModel):
    username: str = ''
    password: str = ''
    expires_at: int | None = None


class ImportUsers(BaseModel):
    users: list[ImportUser]


class StatusUpdate(BaseModel):
    status: Literal['active', 'ban']


class ResetPassword(BaseModel):
    password: str = Field(min_length=1, max_length=128)


class AssignRoles(BaseModel):
    role_ids: list[int]


class RoleCreate(BaseModel):
    code: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=64)
    permission_ids: list[int] = Field(default_factory=list)


class ContestCreate(BaseModel):
    title: str = Field(min_length=1, max_length=128)
    start_at: int | None = None
    end_at: int | None = None
    team_mode: Literal['solo', 'team'] = 'team'
    team_size: int = Field(default=3, ge=2, le=20)


class ContestUpdate(BaseModel):
    title: str | None = None
    start_at: int | None = None
    end_at: int | None = None
    team_mode: Literal['solo', 'team'] | None = None
    team_size: int | None = Field(default=None, ge=2, le=20)
    status: Literal['draft', 'running', 'paused', 'ended'] | None = None
    is_dark_mode: int | None = None
    dark_mode_time: int | None = None
    timeout_minutes: int | None = None
    timeout_rate: float | None = None


class TeamCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)


class JoinByCode(BaseModel):
    code: str = Field(min_length=1, max_length=64)


class ParticipantAdd(BaseModel):
    username: str = Field(min_length=1, max_length=64)


class ParticipantStatus(BaseModel):
    status: Literal['active', 'banned']


class ChallengeCreate(BaseModel):
    title: str = Field(min_length=1, max_length=128)
    category: str | None = None
    difficulty: str | None = None
    description: str | None = None
    initial_score: float
    decay_step: float | None = None
    low_rate: float = 0.1
    is_dynamic: int = 0
    static_flag: str | None = None
    flag_check_mode: str = 'EXACT'
    docker_image: str | None = None
    flag_env_name: str | None = 'FLAG'
    container_port: int | None = Field(default=None, ge=1, le=65535)


class ChallengeUpdate(BaseModel):
    title: str | None = None
    category: str | None = None
    difficulty: str | None = None
    description: str | None = None
    initial_score: float | None = None
    decay_step: float | None = None
    low_rate: float | None = None
    is_published: int | None = None
    static_flag: str | None = None
    flag_check_mode: str | None = None


class SubmitFlag(BaseModel):
    flag: str = Field(min_length=1, max_length=255)


class AnnouncementCreate(BaseModel):
    title: str = Field(min_length=1, max_length=128)
    content: str | None = None


class AnnouncementUpdate(BaseModel):
    title: str | None = None
    content: str | None = None


class WriteupCreate(BaseModel):
    title: str = Field(min_length=1, max_length=128)
    content: str | None = None
