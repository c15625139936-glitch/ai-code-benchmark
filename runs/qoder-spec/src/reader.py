"""CSV 读取与行级解析。

错误分层遵循 spec-v1.1 条 6：
- 文件级错误（文件不存在、缺少表头、必填列缺失、非 UTF-8、CSV 解析失败）
  抛 UserInputError，由 CLI 层映射为退出码 2；
- 行级脏数据（非法日期、未知状态、qty 非正整数、unit_price 空/非数字/为负、
  order_id 或 shop_id 为空、字段数不足）在本层跳过并记 warning，退出码仍为 0。
"""
from __future__ import annotations

import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .errors import UserInputError
from .models import (
    DATETIME_FORMAT,
    REQUIRED_COLUMNS,
    VALID_STATUSES,
    OrderRecord,
    ReadResult,
)


def read_orders(path: str | Path) -> ReadResult:
    """读取订单 CSV，返回合法订单与行级跳过统计。

    Args:
        path: 输入 CSV 路径，按 utf-8-sig 读取以兜底 BOM（spec-v1.1 条 9）。

    Returns:
        ReadResult；0 字节文件视为合法空输入，返回空列表且不产生 warning。

    Raises:
        UserInputError: 文件不存在、缺少表头或必填列、编码或 CSV 结构非法。
    """
    path = Path(path)
    if not path.exists() or not path.is_file():
        raise UserInputError(f"输入文件不存在或不是普通文件：{path}")

    try:
        if path.stat().st_size == 0:
            return ReadResult(orders=[], skipped_count=0, warnings=[])
    except OSError as exc:
        raise UserInputError(f"无法读取输入文件：{path}（{exc}）") from exc

    orders: list[OrderRecord] = []
    warnings: list[str] = []
    skipped_count = 0

    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                raise UserInputError("输入文件缺少表头")

            reader.fieldnames = [
                name.strip() if isinstance(name, str) else name
                for name in reader.fieldnames
            ]
            missing = [col for col in REQUIRED_COLUMNS if col not in reader.fieldnames]
            if missing:
                raise UserInputError(f"输入文件缺少必填列：{', '.join(missing)}")

            for row in reader:
                line_no = reader.line_num
                try:
                    orders.append(_parse_row(row, line_no))
                except ValueError as exc:
                    skipped_count += 1
                    warnings.append(f"warning: 第 {line_no} 行跳过：{exc}")
    except UnicodeDecodeError as exc:
        raise UserInputError(f"输入文件不是有效的 UTF-8 编码：{path}") from exc
    except csv.Error as exc:
        raise UserInputError(f"CSV 解析失败：{path}（{exc}）") from exc
    except OSError as exc:
        raise UserInputError(f"无法读取输入文件：{path}（{exc}）") from exc

    return ReadResult(orders=orders, skipped_count=skipped_count, warnings=warnings)


def _parse_row(row: dict[str | None, str | None], line_no: int) -> OrderRecord:
    """解析单行；任一字段不合法则抛 ValueError，由调用方跳过并计数。"""
    if any(row.get(column) is None for column in REQUIRED_COLUMNS):
        raise ValueError("字段数不足")

    order_id = _clean(row, "order_id")
    shop_id = _clean(row, "shop_id")
    order_time_text = _clean(row, "order_time")
    status = _clean(row, "status")
    sku = _clean(row, "sku")
    qty_text = _clean(row, "qty")
    unit_price_text = _clean(row, "unit_price")

    reasons: list[str] = []
    if not order_id:
        reasons.append("order_id 为空")
    if not shop_id:
        reasons.append("shop_id 为空")
    if status not in VALID_STATUSES:
        reasons.append(f"status 非法：{status or '空'}")

    order_time: datetime | None = None
    try:
        order_time = _parse_order_time(order_time_text)
    except ValueError as exc:
        reasons.append(str(exc))

    qty: int | None = None
    try:
        qty = _parse_qty(qty_text)
    except ValueError as exc:
        reasons.append(str(exc))

    unit_price: Decimal | None = None
    try:
        unit_price = _parse_unit_price(unit_price_text)
    except ValueError as exc:
        reasons.append(str(exc))

    if reasons:
        raise ValueError("；".join(reasons))

    # reasons 为空即表示三项解析全部成功，此处仅用于收窄类型。
    assert order_time is not None and qty is not None and unit_price is not None
    return OrderRecord(
        order_id=order_id,
        shop_id=shop_id,
        order_time=order_time,
        status=status,
        sku=sku,
        qty=qty,
        unit_price=unit_price,
        line_no=line_no,
    )


def _clean(row: dict[str | None, str | None], column: str) -> str:
    value = row.get(column)
    return value.strip() if isinstance(value, str) else ""


def _parse_order_time(value: str) -> datetime:
    """严格按 %Y-%m-%d %H:%M:%S 解析无时区 naive datetime（spec-v1.1 条 4）。"""
    try:
        parsed = datetime.strptime(value, DATETIME_FORMAT)
    except ValueError as exc:
        raise ValueError("order_time 格式非法") from exc
    # 回填校验：挡掉 strptime 会自动归一化的输入（如 2026-02-30、非补零写法）。
    if parsed.strftime(DATETIME_FORMAT) != value:
        raise ValueError("order_time 格式非法")
    return parsed


def _parse_qty(value: str) -> int:
    try:
        qty = int(value)
    except ValueError as exc:
        raise ValueError("qty 非整数") from exc
    if qty <= 0:
        raise ValueError("qty 必须大于 0")
    return qty


def _parse_unit_price(value: str) -> Decimal:
    if not value:
        raise ValueError("unit_price 为空")
    try:
        price = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError("unit_price 非数字") from exc
    if not price.is_finite():
        raise ValueError("unit_price 非有限数字")
    if price < 0:
        raise ValueError("unit_price 不得为负数")
    return price
