"""信息公开反馈受理：反馈凭据、正式受理、牵头组回复席和本地核实。

模型约定
--------
* 一条公开事项的正式地块范围来自 ``关联地块``，标题里的编号只作历史追溯。
* 反馈凭据（``反馈编号``）只属于首次签发它的公开事项；凭据本身不改挂事项。
* 一个反馈凭据最多生成一个 ``受理编号``；受理时快照当时的地块、事项编号和回执，
  之后的人工确认、牵头调整都不覆盖这些快照。
* 联合事项在联合公示期内，任一地块组都可以合法牵头；实际牵头组独占回复席，
  其他地块组只能围绕原反馈编号补交核实材料，不能另发一份办结回复。
* 已办结的反馈不会因为牵头组调整而回到未办结状态。
"""
from __future__ import annotations

from datetime import date
from typing import Any

from app.plot_link import (
    extract_plot_numbers,
    normalize_plot_number,
    record_association_basis,
    record_plot_scope,
)
from app.store import store

FEEDBACK_FIELD = "反馈记录"

RECEIPT_KEYS = (
    "反馈编号", "原反馈编号", "反馈凭据", "凭据编号", "原反馈号", "反馈号", "反馈凭据编号",
)
CONTENT_KEYS = ("反馈内容", "反馈意见", "反馈说明", "意见", "内容")
SCOPE_KEYS = (
    "涉及地块", "界标地块", "界标涉及地块", "地块范围", "关联地块", "地块编号", "涉及地块编号",
)
GROUP_KEYS = (
    "牵头组", "受理组", "处理组", "回复组", "核实组", "提交组", "材料组",
    "牵头地块", "牵头单位", "受理地块组", "受理单位",
)
ACTION_KEYS = ("action", "动作", "操作", "操作名称", "业务动作", "下一步")

LEAD_ACTION_NAMES = {
    "选定牵头组", "指定牵头组", "确定牵头组", "确认牵头组", "牵头确认",
    "选择牵头组", "设定牵头组", "明确牵头组",
}
ACCEPT_ACTION_NAMES = {
    "受理反馈", "正式受理", "接受反馈", "登记受理", "收集反馈", "受理投诉",
}
SUBMIT_ACTION_NAMES = {
    "提交反馈", "登记反馈", "补录反馈", "提交意见", "录入反馈",
}
REPLY_ACTION_NAMES = {
    "处理反馈", "办结反馈", "发出处理结果", "发送处理结果", "回复反馈", "回复", "办结",
}
VERIFY_ACTION_NAMES = {
    "附核实材料", "提交核实材料", "补交核实", "本地核实", "补充核实", "提交核实",
    "核实材料", "附本地核实",
}
CONFIRM_ACTION_NAMES = {"人工确认", "确认受理", "确认投诉", "受理确认"}


def item_number(row: dict[str, Any]) -> str:
    existing = str(row.get("事项编号") or "").strip()
    if existing:
        return existing
    return f"PD-{int(row.get('id', 0)):03d}"


def plot_groups(scope: list[str]) -> list[str]:
    return [f"{code}组" for code in scope]


def normalize_group(value: Any, scope: list[str] | None = None) -> str:
    """把 ``PLOT-001`` / ``PLOT-001组`` / ``一组`` 统一成 ``PLOT-001组``。"""
    text = str(value or "").strip()
    if not text:
        return ""
    code = normalize_plot_number(text)
    if code:
        return f"{code}组"
    cleaned = text.replace(" ", "")
    for group in plot_groups(scope or []):
        if cleaned in (group, group.replace("组", "")):
            return group
    if cleaned.endswith(("组", "队", "单位")):
        base = cleaned.removesuffix("单位").removesuffix("组").removesuffix("队")
        code = normalize_plot_number(base)
        if code:
            return f"{code}组"
    return text


def group_candidates(scope: list[str], values: dict[str, Any]) -> list[str]:
    """合法地块组候选；支持调用方显式给出候选，否则按正式地块范围生成。"""
    for key in GROUP_KEYS:
        raw = values.get(f"{key}候选")
        if raw:
            explicit = extract_plot_numbers(raw)
            if explicit:
                return [f"{code}组" for code in explicit]
    return plot_groups(scope)


def _first(values: dict[str, Any], keys: tuple[str, ...]) -> Any:
    for key in keys:
        if key in values and values.get(key) not in (None, ""):
            return values.get(key)
    return None


def _scope(values: dict[str, Any], *, default: list[str] | None = None) -> list[str]:
    raw = _first(values, SCOPE_KEYS)
    codes = extract_plot_numbers(raw)
    return codes if codes else list(default or [])


def item_scope(row: dict[str, Any]) -> list[str]:
    return record_plot_scope(row)


def _feedback_rows(row: dict[str, Any]) -> list[dict[str, Any]]:
    records = row.get(FEEDBACK_FIELD)
    return records if isinstance(records, list) else []


def record_feedback(row: dict[str, Any]) -> list[dict[str, Any]]:
    return _feedback_rows(row)


def find_receipt_in_item(row: dict[str, Any], receipt_number: str) -> dict[str, Any] | None:
    number = str(receipt_number or "").strip()
    if not number:
        return None
    for record in _feedback_rows(row):
        if str(record.get("反馈编号") or "").strip() == number:
            return record
    return None


def locate_receipt(
    receipt_number: str, *, current_row: dict[str, Any] | None = None
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """在全部公开事项中定位凭据，返回 (事项, 凭据)。

    ``current_row`` 提供时仍会继续扫描其他事项，用于阻止同一凭据被挂到
    另一个已有事项。
    """
    number = str(receipt_number or "").strip()
    if not number:
        return None, None
    rows = store.rows("public_disclose")
    if current_row is not None and current_row not in rows:
        rows = [current_row, *rows]
    for row in rows:
        record = find_receipt_in_item(row, number)
        if record is not None:
            return row, record
    return None, None


def duplicate_receipt_in_other_item(
    receipt_number: str, row: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]] | None:
    number = str(receipt_number or "").strip()
    for other in store.rows("public_disclose"):
        if other is row:
            continue
        record = find_receipt_in_item(other, number)
        if record is not None:
            return other, record
    return None, None


def _next_number(prefix: str, existing: list[str]) -> str:
    year = date.today().year
    highest = 0
    marker = f"{prefix}-{year}-"
    for value in existing:
        text = str(value or "")
        if text.startswith(marker):
            try:
                highest = max(highest, int(text[len(marker):]))
            except ValueError:
                continue
    return f"{marker}{highest + 1:04d}"


def _all_receipt_numbers() -> list[str]:
    numbers = []
    for row in store.rows("public_disclose"):
        for record in _feedback_rows(row):
            number = str(record.get("反馈编号") or "").strip()
            if number:
                numbers.append(number)
    return numbers


def _all_acceptance_numbers() -> list[str]:
    numbers = []
    for row in store.rows("public_disclose"):
        for record in _feedback_rows(row):
            number = str(record.get("受理编号") or "").strip()
            if number:
                numbers.append(number)
    return numbers


def new_receipt_number() -> str:
    return _next_number("FB", _all_receipt_numbers())


def new_acceptance_number() -> str:
    return _next_number("SL", _all_acceptance_numbers())


def find_receipt(receipt_number: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    return locate_receipt(receipt_number)


def _copy_record(record: dict[str, Any]) -> dict[str, Any]:
    """返回不含嵌套可变引用的副本，避免视图改动污染存储中的凭据。"""
    copied = dict(record)
    if isinstance(record.get("核实材料"), list):
        copied["核实材料"] = [dict(item) for item in record["核实材料"]]
    if isinstance(record.get("补充说明"), list):
        copied["补充说明"] = [dict(item) for item in record["补充说明"]]
    if isinstance(record.get("回复"), dict):
        copied["回复"] = dict(record["回复"])
    return copied


def _receipt_scope(row: dict[str, Any], record: dict[str, Any]) -> list[str]:
    for key in ("受理地块", "涉及地块", "签发时地块范围"):
        codes = extract_plot_numbers(record.get(key))
        if codes:
            return codes
    return item_scope(row)


def receipt_view(row: dict[str, Any], record: dict[str, Any]) -> dict[str, Any]:
    """重新打开事项/凭据时看到的跨地块视图：回复席与核实席位。"""
    scope = item_scope(row)
    lead = normalize_group(row.get("牵头组"), scope)
    candidates = plot_groups(scope)
    accepted_group = normalize_group(record.get("受理组"), scope)
    status = str(record.get("状态") or "待受理")
    history = record.get("受理快照记录")
    history = history if isinstance(history, list) else []

    if lead:
        can_reply = [lead] if status != "已办结" else []
        can_verify = [group for group in candidates if group != lead]
    elif accepted_group and accepted_group in candidates:
        can_reply = [accepted_group] if status != "已办结" else []
        can_verify = [group for group in candidates if group != accepted_group]
    else:
        can_reply = []
        can_verify = candidates

    view = _copy_record(record)
    view.update(
        {
            "事项编号": item_number(row),
            "公开事项": row.get("公开事项"),
            "关联依据": row.get("关联依据") or record_association_basis(row),
            "关联地块范围": scope,
            "地块范围": "、".join(scope),
            "牵头组": lead,
            "牵头组候选": candidates,
            "受理组": accepted_group,
            "是否已受理": bool(record.get("受理编号")),
            "是否已办结": status == "已办结",
            "回复席": {
                "牵头组": lead,
                "可发回复组": can_reply,
                "可补核实组": can_verify,
                "说明": (
                    "该反馈已办结，回复席已关闭" if status == "已办结"
                    else "牵头组独占回复席" if lead
                    else ("尚未选定牵头组，受理组可继续办理" if accepted_group
                          else "尚未选定牵头组，需先确定合法牵头组")
                ),
            },
            "受理快照": {
                "受理编号": record.get("受理编号", ""),
                "受理地块": record.get("受理地块", []),
                "受理事项编号": record.get("受理事项编号", ""),
                "受理回执": record.get("受理回执", ""),
                "原事项编号": record.get("原事项编号", ""),
                "已确认": bool(record.get("人工确认")),
            },
            "受理快照记录": history,
        }
    )
    return view


def item_feedback_view(row: dict[str, Any]) -> dict[str, Any]:
    scope = item_scope(row)
    records = [receipt_view(row, record) for record in _feedback_rows(row)]
    return {
        "事项编号": item_number(row),
        "公开事项": row.get("公开事项"),
        "关联依据": row.get("关联依据") or record_association_basis(row),
        "关联地块范围": scope,
        "地块范围": "、".join(scope),
        "牵头组": normalize_group(row.get("牵头组"), scope),
        "牵头组候选": plot_groups(scope),
        "反馈记录": records,
        "受理记录": [view for view in records if view.get("是否已受理")],
        "未办结反馈": [view for view in records if not view.get("是否已办结")],
    }


def open_item_by_receipt(
    receipt_number: str, *, current_row: dict[str, Any] | None = None
) -> dict[str, Any] | None:
    """居民从原反馈号重新打开同一事项，查看跨界意见与回复席分配。"""
    row, record = locate_receipt(receipt_number, current_row=current_row)
    if row is None or record is None:
        return None
    detail = item_feedback_view(row)
    detail["打开凭据"] = receipt_view(row, record)
    return detail


def _receipt_status(record: dict[str, Any]) -> str:
    return str(record.get("状态") or "待受理")


def _validate_scope(row: dict[str, Any], groups: list[str], *, label: str) -> str:
    if not groups:
        return ""
    scope = item_scope(row)
    outside = [code for code in groups if code not in scope]
    if outside:
        return (
            f"{label}地块 {'、'.join(outside)} 不在公开事项正式关联范围 "
            f"{'、'.join(scope) or '（空）'}，请按关联依据核对后再提交"
        )
    return ""


def submit_feedback(
    row: dict[str, Any], values: dict[str, Any], remark: str | None = None
) -> tuple[dict[str, Any] | None, str]:
    """居民按原反馈号提交/补录一条反馈，不生成正式受理。"""
    number = str(_first(values, RECEIPT_KEYS) or "").strip()
    content = _first(values, CONTENT_KEYS)
    requested_scope = _scope(values)
    now = str(values.get("提交时间") or date.today().isoformat())

    if number:
        other_row, other_record = duplicate_receipt_in_other_item(number, row)
        if other_record is not None:
            return None, f"反馈凭据 {number} 属于事项 {item_number(other_row)}，不能改挂到当前事项"
        record = find_receipt_in_item(row, number)
        if record is None:
            record = {
                "反馈编号": number,
                "原事项编号": item_number(row),
                "签发时地块范围": item_scope(row),
                "提交人": values.get("提交人") or "居民",
                "状态": "待受理",
                "受理编号": "",
                "核实材料": [],
                "回复": None,
            }
            row.setdefault(FEEDBACK_FIELD, []).append(record)
        else:
            if requested_scope:
                error = _validate_scope(row, requested_scope, label="反馈涉及")
                if error:
                    return None, error
            if str(record.get("原事项编号") or item_number(row)) != item_number(row):
                return None, (
                    f"反馈凭据 {number} 的原事项编号是 {record.get('原事项编号')}，"
                    f"不能改挂到事项 {item_number(row)}"
                )
            if _receipt_status(record) == "已办结":
                # 已办结的同事项旧反馈不因再次提交而重开。
                if content:
                    record.setdefault("补充说明", []).append(
                        {"内容": content, "时间": now, "受理编号": record.get("受理编号", "")}
                    )
                return record, "该反馈已经办结，补充内容已记录但不重开"
            if content:
                record["反馈内容"] = content
            if requested_scope:
                record["涉及地块"] = requested_scope
            record["提交时间"] = now
            if values.get("提交人"):
                record["提交人"] = values.get("提交人")
    else:
        requested_item = str(
            values.get("事项编号") or values.get("原事项编号") or ""
        ).strip()
        if requested_item and requested_item != item_number(row):
            return None, f"事项编号 {requested_item} 与当前事项 {item_number(row)} 不一致"
        scope = requested_scope or item_scope(row)
        error = _validate_scope(row, requested_scope, label="反馈涉及")
        if error:
            return None, error
        record = {
            "反馈编号": new_receipt_number(),
            "原事项编号": item_number(row),
            "签发时地块范围": item_scope(row),
            "提交人": values.get("提交人") or "居民",
            "反馈内容": content or "",
            "涉及地块": scope,
            "提交时间": now,
            "状态": "待受理",
            "受理编号": "",
            "核实材料": [],
            "回复": None,
        }
        row.setdefault(FEEDBACK_FIELD, []).append(record)

    if content:
        record["反馈内容"] = content
    if requested_scope:
        record["涉及地块"] = requested_scope
    if remark:
        record["备注"] = remark
    return record, f"反馈 {record['反馈编号']} 已提交，原事项 {item_number(row)} 尚待正式受理"


def normalize_action(action: str, values: dict[str, Any] | None = None) -> str:
    """动作名既可能在顶层，也可能在 values 里；两者都接受。"""
    text = str(action or "").strip()
    if text:
        return text
    if values:
        candidate = _first(values, ACTION_KEYS)
        if candidate:
            return str(candidate).strip()
    return ""


def accept_feedback(
    row: dict[str, Any], values: dict[str, Any], remark: str | None = None
) -> tuple[dict[str, Any] | None, str]:
    """按正式关联依据受理反馈；一个原凭据只落一项正式受理。"""
    scope = item_scope(row)
    if not scope:
        return None, "公开事项缺少关联地块，无法按正式依据受理反馈"

    number = str(_first(values, RECEIPT_KEYS) or "").strip()
    if not number:
        # 只有事项本身已经存在唯一待受理凭据时才允许省略编号。
        pending = [r for r in _feedback_rows(row) if _receipt_status(r) == "待受理"]
        if len(pending) != 1:
            return None, "请提供原反馈编号，经办人须从原凭据续办"
        number = str(pending[0].get("反馈编号") or "")
    if not number:
        return None, "缺少原反馈编号，无法核验关联依据"

    other_row, other_record = duplicate_receipt_in_other_item(number, row)
    if other_record is not None:
        return None, (
            f"反馈凭据 {number} 已属于事项 {item_number(other_row)}，"
            "人工确认也不能挂到当前事项"
        )

    record = find_receipt_in_item(row, number)
    if record is None:
        return None, f"当前事项未找到原反馈凭据 {number}"

    if record.get("受理编号"):
        return None, (
            f"反馈凭据 {number} 已生成正式受理 {record['受理编号']}，"
            "一个原凭据只能落一项正式受理"
        )
    if _receipt_status(record) == "已办结":
        return None, f"反馈 {number} 已办结，不随牵头调整重开"

    requested = _scope(values, default=extract_plot_numbers(record.get("涉及地块")))
    requested = requested or scope
    error = _validate_scope(row, requested, label="反馈涉及")
    if error:
        return None, error
    requested_item = str(
        values.get("事项编号") or values.get("原事项编号") or values.get("受理事项编号") or ""
    ).strip()
    if requested_item and requested_item != item_number(row):
        return None, (
            f"反馈凭据 {number} 的原事项编号是 {item_number(row)}，"
            f"不能改挂到事项 {requested_item}"
        )
    if record.get("原事项编号") and str(record["原事项编号"]) != item_number(row):
        return None, (
            f"反馈凭据 {number} 签发于事项 {record['原事项编号']}，"
            f"不能改挂到事项 {item_number(row)}"
        )

    group_text = normalize_group(
        _first(values, ("受理组", "牵头组", "处理组", "受理地块组", "受理单位")), scope
    )
    candidates = group_candidates(scope, values)
    if group_text and group_text not in candidates:
        return None, f"受理组 {group_text} 不是事项 {item_number(row)} 的合法地块组"

    acceptance_number = new_acceptance_number()
    now = str(values.get("受理时间") or date.today().isoformat())
    snapshot_scope = list(requested)
    record.setdefault("受理快照记录", []).append(
        {
            "受理编号": acceptance_number,
            "受理地块": list(snapshot_scope),
            "受理事项编号": item_number(row),
            "受理回执": number,
            "受理组": group_text,
            "受理时间": now,
            "关联依据": row.get("关联依据") or record_association_basis(row),
        }
    )
    record.update(
        {
            "状态": "已受理",
            "受理编号": acceptance_number,
            "受理组": group_text or (plot_groups(scope)[0] if len(plot_groups(scope)) == 1 else ""),
            "受理时间": now,
            # 受理快照：保留当时地块、事项编号和相关回执，后续只读。
            "受理地块": snapshot_scope,
            "受理事项编号": item_number(row),
            "受理回执": number,
            "关联依据": row.get("关联依据") or record_association_basis(row),
        }
    )
    if not group_text and len(plot_groups(scope)) == 1:
        record["受理组"] = plot_groups(scope)[0]
    if remark:
        record["受理备注"] = remark
    row["受理编号"] = acceptance_number
    return record, (
        f"反馈 {number} 已按 {row.get('关联依据') or record_association_basis(row)} "
        f"正式受理，受理编号 {acceptance_number}"
    )


def designate_lead(
    row: dict[str, Any], values: dict[str, Any], remark: str | None = None
) -> tuple[dict[str, Any] | None, str]:
    scope = item_scope(row)
    if not scope:
        return None, "公开事项缺少关联地块，无法确定牵头组"
    group = normalize_group(_first(values, GROUP_KEYS), scope)
    if not group:
        return None, "请指定牵头组"
    if group not in plot_groups(scope):
        return None, f"牵头组 {group} 不在事项正式地块范围 {'、'.join(scope)} 内"
    row["牵头组"] = group
    if remark:
        row["牵头说明"] = remark
    # 已办结反馈保持已办结，不因牵头调整重开。
    return {"牵头组": group, "牵头组候选": plot_groups(scope)}, f"牵头组已确定为 {group}"


def confirm_receipt(
    row: dict[str, Any], values: dict[str, Any], remark: str | None = None
) -> tuple[dict[str, Any] | None, str]:
    """人工确认已受理的投诉，只留痕，不改变受理地块/事项编号/回执快照。"""
    number = str(_first(values, RECEIPT_KEYS) or "").strip()
    record = find_receipt_in_item(row, number) if number else None
    if record is None:
        return None, f"当前事项未找到原反馈凭据 {number or '（未提供编号）'}"
    if not record.get("受理编号"):
        return None, f"反馈 {number} 尚未正式受理，不能人工确认"
    if record.get("人工确认"):
        return None, f"反馈 {number} 已由 {record.get('人工确认')} 确认，不能重复确认"
    record["人工确认"] = str(values.get("确认人") or values.get("经办人") or "经办人")
    record["确认时间"] = str(values.get("确认时间") or date.today().isoformat())
    if remark:
        record["确认备注"] = remark
    # 快照保持不变：确认后仍保留受理当时的地块、事项编号和回执。
    return record, (
        f"反馈 {number} 已人工确认，保留受理快照 "
        f"{record.get('受理编号')} / {record.get('受理事项编号')} / {record.get('受理回执')}"
    )


def reply_feedback(
    row: dict[str, Any], values: dict[str, Any], remark: str | None = None
) -> tuple[dict[str, Any] | None, str]:
    scope = item_scope(row)
    number = str(_first(values, RECEIPT_KEYS) or "").strip()
    record = find_receipt_in_item(row, number) if number else None
    if record is None:
        pending = [r for r in _feedback_rows(row) if r.get("受理编号") and _receipt_status(r) != "已办结"]
        if len(pending) != 1:
            return None, "请提供原反馈编号，从原号进入回复席"
        record = pending[0]
        number = str(record.get("反馈编号") or "")
    if not record:
        return None, "当前事项未找到可办结的原反馈凭据"
    if not record.get("受理编号"):
        return None, f"反馈 {number} 尚未正式受理，不能直接发出处理结果"
    if _receipt_status(record) == "已办结":
        return None, f"反馈 {number} 已有办结回复（{record.get('受理编号')}），不能发出第二份办结回复"

    group_text = _first(values, ("处理组", "回复组", "牵头组", "受理组", "受理地块组", "受理单位"))
    provided = normalize_group(group_text, scope) if group_text else ""
    lead = normalize_group(row.get("牵头组"), scope)
    accepted = normalize_group(record.get("受理组"), scope)
    if not lead:
        if accepted and accepted in plot_groups(scope):
            # 尚未选定牵头组时，最先正式受理的地块组可继续办理；其他组不能抢先办结。
            if provided and provided != accepted:
                return None, (
                    f"受理组是 {accepted}；{provided} 只能从原反馈编号补交本地核实，"
                    "不能发出第二份办结回复"
                )
            lead = accepted
        else:
            if not provided:
                return None, "尚未选定牵头组，无法确定回复席"
            # 联合公示期内任一合法地块组都可以牵头；第一个实际回复的合法组成为牵头组。
            if provided not in plot_groups(scope):
                return None, f"{provided} 不是事项的合法地块组，不能牵头回复"
            lead = provided
        row["牵头组"] = lead
    elif provided and provided != lead:
        return None, (
            f"实际牵头组是 {lead}；{provided} 只能从原反馈编号补交本地核实，"
            "不能发出第二份办结回复"
        )

    content = _first(values, ("处理结果", "回复内容", "处理意见", "内容")) or ""
    now = str(values.get("回复时间") or date.today().isoformat())
    record.update(
        {
            "状态": "已办结",
            "回复": {
                "回复组": lead,
                "受理编号": record.get("受理编号"),
                "受理回执": record.get("反馈编号"),
                "内容": content,
                "时间": now,
            },
            "办结时间": now,
        }
    )
    if remark:
        record["办结备注"] = remark
    return record, f"牵头组 {lead} 已从反馈 {number} 的回复席发出处理结果"


def add_verification(
    row: dict[str, Any], values: dict[str, Any], remark: str | None = None
) -> tuple[dict[str, Any] | None, str]:
    scope = item_scope(row)
    number = str(_first(values, RECEIPT_KEYS) or "").strip()
    record = find_receipt_in_item(row, number) if number else None
    if record is None:
        pending = [r for r in _feedback_rows(row) if r.get("受理编号")]
        if len(pending) != 1:
            return None, "请提供原反馈编号，附核实材料必须沿用第一次受理编号"
        record = pending[0]
        number = str(record.get("反馈编号") or "")
    if not record:
        return None, "当前事项未找到原反馈凭据"
    if not record.get("受理编号"):
        return None, f"反馈 {number} 尚未正式受理，没有可沿用的受理编号"

    group_text = _first(values, ("核实组", "提交组", "材料组", "处理组", "牵头组"))
    group = normalize_group(group_text, scope) if group_text else ""
    lead = normalize_group(row.get("牵头组"), scope)
    if group and group not in plot_groups(scope):
        return None, f"{group} 不是事项的合法地块组"
    if group and lead and group == lead:
        return None, f"{lead} 是实际牵头组，请从原号进入回复席发出处理结果，核实材料由其他地块组提交"

    content = _first(values, ("核实内容", "核实材料", "材料", "内容")) or ""
    now = str(values.get("核实时间") or date.today().isoformat())
    material = {
        "核实组": group,
        "核实内容": content,
        "受理编号": record.get("受理编号"),
        "反馈编号": record.get("反馈编号"),
        "时间": now,
    }
    if remark:
        material["备注"] = remark
    record.setdefault("核实材料", []).append(material)
    # 只补材料，不改受理编号，也不把已办结反馈重新打开。
    return record, (
        f"{group or '本地'} 已围绕反馈 {number} 提交核实材料，"
        f"沿用受理编号 {record.get('受理编号')}"
    )


def feedback_for_receipt(
    receipt_number: str, *, current_row: dict[str, Any] | None = None
) -> dict[str, Any] | None:
    row, record = locate_receipt(receipt_number, current_row=current_row)
    if row is None or record is None:
        return None
    return receipt_view(row, record)


def submissions_for_item(row: dict[str, Any]) -> list[dict[str, Any]]:
    return [receipt_view(row, record) for record in _feedback_rows(row)]
