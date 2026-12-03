"""通用接口契约；模块字段由领域服务持有，不再为每个模块复制一份模型类。"""
from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PageResult(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int = 1
    size: int = 20


class ActionResult(BaseModel):
    ok: bool
    message: str
    entry: dict[str, Any] | None = None


class EntryPayload(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)
    remark: str | None = None


class ActionPayload(BaseModel):
    action: str
    remark: str | None = None


class ClaimSlipPayload(BaseModel):
    pollution_id: int
    point: str
    time_window: str
    team: str
    operator: str


class ReassignPayload(BaseModel):
    slip_id: int
    target_pollution_id: int
    team: str
    operator: str
    reason: str = ""


class DispatchConfirmPayload(BaseModel):
    operator: str


class ReassignDecisionPayload(BaseModel):
    approve: bool
    operator: str
    note: str = ""


class MaterialPayload(BaseModel):
    operator: str
    material: str
    sample_code: str
    observed: str = ""
