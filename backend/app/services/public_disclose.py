"""信息公开领域服务：公开事项登记、反馈受理、牵头组回复席和本地核实。

公开事项的正式地块范围来自 ``关联地块``（完整 PLOT 编号），标题里的编号只
作历史追溯，不能用来判断归属。反馈受理、牵头组和回复席规则见
``app.services.disclose_feedback``。
"""
from __future__ import annotations

from typing import Any

from app.plot_link import (
    disclosure_matches_plot,
    extract_plot_numbers,
    normalize_plot_number,
    record_plot_scope,
)
from app.services.base import BaseModuleService
from app.services import disclose_feedback as fb
from app.store import store

CONFIRM_ACTION_NAMES = fb.CONFIRM_ACTION_NAMES


class PublicDiscloseService(BaseModuleService):
    MODULE = "public_disclose"
    ENTITY = "公开档案"
    OPERATION_TERM = "编制公开"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "公开事项", "关联地块", "公开内容", "公开渠道", "公开时间",
        "反馈情况", "发布人", "发布日期", "备注说明",
    ]
    REQUIRED_FIELDS = ["公开事项", "公开内容", "公开渠道"]
    STATUS_ORDER = ["待公开", "已公开", "已反馈", "已处理"]
    ACTION_RULES = {
        "编制公开": "已公开",
        "发布公示": "已反馈",
        "提交反馈": "已反馈",
        "受理反馈": "已反馈",
        "选定牵头组": "已反馈",
        "处理反馈": "已处理",
        "办结反馈": "已处理",
        "回复": "已处理",
        "办结": "已处理",
        "人工确认": "已处理",
        "附核实材料": "已反馈",
    }
    NEGATIVE_ACTIONS = []

    def _decorate(self, row: dict[str, Any]) -> dict[str, Any]:
        scope = record_plot_scope(row)
        records = row.get(fb.FEEDBACK_FIELD)
        records = records if isinstance(records, list) else []
        view = dict(row)
        view["事项编号"] = fb.item_number(row)
        view["关联地块"] = "、".join(scope)
        view["关联地块范围"] = scope
        view["地块范围"] = "、".join(scope)
        view["关联依据"] = row.get("关联依据") or fb.record_association_basis(row)
        view["牵头组"] = fb.normalize_group(row.get("牵头组"), scope)
        view["反馈数量"] = len(records)
        view["受理数量"] = sum(1 for r in records if r.get("受理编号"))
        view["未办结数量"] = sum(
            1 for r in records if r.get("受理编号") and r.get("状态") != "已办结"
        )
        if records:
            latest = records[-1]
            view["反馈编号"] = latest.get("反馈编号", "")
            view["受理编号"] = latest.get("受理编号", "")
        return view

    def list_entries(
        self,
        *,
        filters: dict[str, str] | None = None,
        keyword: str | None = None,
        status: str | None = None,
        page: int = 1,
        size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        rows = list(store.rows(self.MODULE))
        for field, expected in (filters or {}).items():
            if field == "关联地块":
                # 按完整编号过滤：PLOT-001 不能带出只关联 PLOT-0011 的事项。
                code = normalize_plot_number(expected)
                rows = [row for row in rows if code and disclosure_matches_plot(row, code)]
            elif field in self.LIST_FIELDS:
                rows = [
                    row for row in rows
                    if expected.casefold() in str(row.get(field, "")).casefold()
                ]
        if keyword and self.LIST_FIELDS:
            field = self.LIST_FIELDS[0]
            rows = [row for row in rows if keyword.casefold() in str(row.get(field, "")).casefold()]
        if status:
            rows = [row for row in rows if row.get("status") == status]
        total = len(rows)
        start = (page - 1) * size
        return [self._decorate(row) for row in rows[start:start + size]], total

    def get_entry(self, entry_id: int) -> dict[str, Any] | None:
        row = store.find(self.MODULE, entry_id)
        return self._decorate(row) if row is not None else None

    def feedback_detail(self, entry_id: int) -> dict[str, Any] | None:
        row = store.find(self.MODULE, entry_id)
        if row is None:
            return None
        return fb.item_feedback_view(row)

    def _create_entry(self, values: dict[str, Any]):
        values = dict(values)
        scope = extract_plot_numbers(values.get("关联地块"))
        if values.get("关联地块") and not scope:
            return None, ["关联地块：请填写完整地块编号，如 PLOT-001"]
        values["关联地块"] = "、".join(scope)
        # 联系方式等附加上下文只做留痕，不参与地块归属判断。
        context = {
            key: values.get(key)
            for key in ("反馈页面", "来源", "提交渠道", "联系方式", "补充说明")
            if values.get(key)
        }
        entry, missing = super()._create_entry(values)
        if entry is None:
            return entry, missing
        entry["关联地块"] = scope
        entry["事项编号"] = fb.item_number(entry)
        entry[fb.FEEDBACK_FIELD] = []
        entry["反馈上下文"] = context
        if scope:
            entry["关联依据"] = values.get("关联依据") or f"关联地块字段 {'、'.join(scope)}"
        return self._decorate(entry), []

    def _run_action(  # noqa: C901 - 每个动作分派给 disclose_feedback
        self,
        entry_id: int,
        action: str,
        *,
        values: dict[str, Any] | None = None,
        remark: str | None = None,
    ):
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
        values = values or {}
        action = fb.normalize_action(action, values)

        if action in fb.SUBMIT_ACTION_NAMES:
            record, message = fb.submit_feedback(entry, values, remark)
            if record is None:
                return None, message
            if record.get("状态") != "已办结":
                entry["status"] = "已反馈"
                entry["pending"] = True
            return self._decorate(entry), message

        if action in fb.ACCEPT_ACTION_NAMES:
            record, message = fb.accept_feedback(entry, values, remark)
            if record is None:
                return None, message
            entry["status"] = "已反馈"
            entry["pending"] = True
            return self._decorate(entry), message

        if action in fb.LEAD_ACTION_NAMES:
            result, message = fb.designate_lead(entry, values, remark)
            if result is None:
                return None, message
            return self._decorate(entry), message

        if action in fb.REPLY_ACTION_NAMES:
            record, message = fb.reply_feedback(entry, values, remark)
            if record is None:
                return None, message
            if any(r.get("状态") != "已办结" for r in fb.record_feedback(entry)):
                entry["status"] = "已反馈"
                entry["pending"] = True
            else:
                entry["status"] = "已处理"
                entry["pending"] = False
            return self._decorate(entry), message

        if action in fb.VERIFY_ACTION_NAMES:
            record, message = fb.add_verification(entry, values, remark)
            if record is None:
                return None, message
            return self._decorate(entry), message

        if action in CONFIRM_ACTION_NAMES:
            record, message = fb.confirm_receipt(entry, values, remark)
            if record is None:
                return None, message
            return self._decorate(entry), message

        # 编制公开 / 发布公示等通用动作沿用配置的状态流转。
        target = self.ACTION_RULES.get(action)
        if target is None:
            return None, f"动作「{action}」不属于{self.MODULE}可执行范围"
        entry["status"] = target
        entry["pending"] = target not in ("已处理",)
        return self._decorate(entry), f"{self.ENTITY}已{action}"
