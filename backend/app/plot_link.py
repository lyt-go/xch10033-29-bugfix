"""地块编号归一化与公开事项关联查询。

公开事项的关联关系以 ``关联地块`` 字段为正式依据。旧数据没有结构化字段时，
才从标题/内容里提取完整的 PLOT 编号作为兼容依据。这里所有比较都按完整编号
进行，绝不做子串判断，避免 PLOT-001 把 PLOT-0011 的事项一起带出来。
"""
from __future__ import annotations

import re
from typing import Any, Iterable

# PLOT-001 / PLOT001 / PLOT-0011 都能识别；后面的字符不能继续是数字或字母，
# 这样 PLOT-0011 不会被截成 PLOT-001。
_PLOT_TOKEN = re.compile(r"PLOT\s*[-－—]?\s*(\d+)(?![\dA-Za-z])", re.IGNORECASE)
_PLOT_QUERY = re.compile(
    r"^\s*PLOT\s*[-－—]?\s*(\d+)(?![\dA-Za-z])", re.IGNORECASE
)

ASSOCIATION_FIELDS = ("关联地块", "地块范围", "涉及地块", "关联依据地块")


def normalize_plot_number(value: Any) -> str:
    """把用户输入或字段中的单个地块编号归一成 ``PLOT-001`` 形式。

    不能识别时返回空串，调用方应当按“无匹配”处理，而不是退化成包含匹配。
    """
    if value is None:
        return ""
    match = _PLOT_QUERY.match(str(value))
    if not match:
        return ""
    return f"PLOT-{match.group(1)}"


def extract_plot_numbers(value: Any) -> list[str]:
    """从任意文本中提取完整 PLOT 编号，保持首次出现顺序并去重。"""
    if value is None:
        return []
    if isinstance(value, (list, tuple, set)):
        parts: Iterable[Any] = value
    else:
        parts = (value,)
    found: list[str] = []
    for part in parts:
        if isinstance(part, (list, tuple, set)):
            nested = extract_plot_numbers(part)
        else:
            nested = [f"PLOT-{m.group(1)}" for m in _PLOT_TOKEN.finditer(str(part or ""))]
        for code in nested:
            if code not in found:
                found.append(code)
    return found


def record_plot_scope(row: dict[str, Any]) -> list[str]:
    """返回一条公开事项的正式地块范围。

    结构化的关联字段优先；只要字段里能读出完整编号，就以字段为准，避免标题
    中的旧编号把事项挂到别的地块。字段为空（旧数据或未填）时才从公开事项
    标题和公开内容中提取完整编号，兼容历史公告。
    """
    for field in ASSOCIATION_FIELDS:
        if field in row and row.get(field) is not None:
            codes = extract_plot_numbers(row.get(field))
            if codes:
                return codes
    return extract_plot_numbers([row.get("公开事项"), row.get("公开内容")])


def record_association_basis(row: dict[str, Any]) -> str:
    """说明该事项的地块范围来自哪个字段，供受理反馈时核对。"""
    for field in ASSOCIATION_FIELDS:
        if field in row and row.get(field) is not None:
            if extract_plot_numbers(row.get(field)):
                return f"{field}字段"
    return "公开事项标题/公开内容完整编号"


def disclosure_matches_plot(row: dict[str, Any], plot_number: Any) -> bool:
    """完整编号匹配；PLOT-001 与 PLOT-0011 是两个不同地块。"""
    code = normalize_plot_number(plot_number)
    if not code:
        return False
    return code in record_plot_scope(row)


def public_disclosures_for_plot(
    plot_number: Any, rows: Iterable[dict[str, Any]] | None = None
) -> list[dict[str, Any]]:
    """按地块查询公开事项，并给每条结果带上完整地块范围和关联依据。"""
    from app.store import store

    source = list(rows) if rows is not None else store.rows("public_disclose")
    code = normalize_plot_number(plot_number)
    matches: list[dict[str, Any]] = []
    for row in source:
        if not disclosure_matches_plot(row, code):
            continue
        enriched = dict(row)
        scope = record_plot_scope(row)
        enriched["事项编号"] = str(row.get("事项编号") or f"PD-{int(row.get('id', 0)):03d}")
        enriched["关联地块"] = "、".join(scope)
        enriched["关联地块范围"] = scope
        enriched["地块范围"] = "、".join(scope)
        enriched["关联依据"] = record_association_basis(row)
        enriched["查询地块"] = code
        matches.append(enriched)
    return matches


def join_plot_codes(values: Any) -> str:
    return "、".join(extract_plot_numbers(values))


def plot_groups(values: Any) -> list[str]:
    """按地块得到一个可参与牵头/受理的组名列表。"""
    return [f"{code}组" for code in extract_plot_numbers(values)]
