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
    # 允许调用方把反馈编号、处理组等直接写在顶层，路由层会并入 values，
    # 这样两种写法（values 包裹 / 顶层平铺）都能用。
    model_config = {"extra": "allow"}

    action: str
    values: dict[str, Any] = Field(default_factory=dict)
    remark: str | None = None

    def merged_values(self) -> dict[str, Any]:
        extra = dict(self.model_extra or {})
        extra.update(self.values)
        return extra
