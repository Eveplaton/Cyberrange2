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


class TeamCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)


class JoinByCode(BaseModel):
    code: str = Field(min_length=1, max_length=64)


class ParticipantAdd(BaseModel):
    username: str = Field(min_length=1, max_length=64)


class ParticipantStatus(BaseModel):
    status: Literal['active', 'banned']
