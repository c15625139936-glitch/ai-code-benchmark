"""CSV 读取与行级解析。"""
import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .errors import UserInputError
from .models import (
    DATETIME_FORMAT,
    OrderRecord,
    ReadResult,
    REQUIRED_COLUMNS,
    VALID_STATUSES,
)


def read_orders(path: Path) -> ReadResult:
    """读取订单 CSV 并返回解析结果。

    错误分层遵循 spec-v1.1 条 6:
    - 文件级错误（不存在、必填列缺失、UTF-8 解码失败、CSV 解析失败）
      以 UserInputError 抛出，调用方映射为退出码 2。
    - 行级脏数据（非法日期、未知状态、qty<=0、unit_price 空或非数字）
      在本函数内跳过并记录 warning，不计入 orders，skipped_count 递增。

    空文件（size=0）视为合法输入，返回空 orders 和 0 skipped。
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

            # 表头字段 strip 前后空白，兼容带空格的列名
            normalized = [name.strip() if name is not None else name
                          for name in reader.fieldnames]
            reader.fieldnames = normalized  # type: ignore[assignment]

            missing = [col for col in REQUIRED_COLUMNS if col not in normalized]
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
        raise UserInputError(
            f"输入文件不是有效的 UTF-8 编码：{path}"
        ) from exc
    except csv.Error as exc:
        raise UserInputError(f"CSV 解析失败：{path}（{exc}）") from exc
    except OSError as exc:
        raise UserInputError(f"无法读取输入文件：{path}（{exc}）") from exc

    return ReadResult(orders=orders, skipped_count=skipped_count, warnings=warnings)


def _parse_row(
    row: dict[str | None, str | None],
    line_no: int,
) -> OrderRecord:
    """解析单行。任一字段不合法则抛 ValueError，由调用方捕获并计数。"""
    reasons: list[str] = []

    # 字段数不足 — csv.DictReader 对缺失列会给 None
    if any(row.get(col) is None for col in REQUIRED_COLUMNS):
        reasons.append("字段数不足")
        raise ValueError("；".join(reasons))

    order_id = _clean(row, "order_id")
    shop_id = _clean(row, "shop_id")
    order_time_text = _clean(row, "order_time")
    status = _clean(row, "status")
    sku = _clean(row, "sku")
    qty_text = _clean(row, "qty")
    unit_price_text = _clean(row, "unit_price")

    # order_id / shop_id 空字符串视为脏数据
    if not order_id:
        reasons.append("order_id 为空")
    if not shop_id:
        reasons.append("shop_id 为空")

    # 状态必须在白名单内（空字符串也属未知）
    if status not in VALID_STATUSES:
        reasons.append(f"status 非法：{status or '空'}")

    # 解析 order_time（严格格式）
    try:
        order_time = _parse_order_time(order_time_text)
    except ValueError as exc:
        reasons.append(str(exc))
        order_time = None  # type: ignore[assignment]  # 只是占位，实际下面会走

    # 解析 qty（正整数）
    try:
        qty = _parse_qty(qty_text)
    except ValueError as exc:
        reasons.append(str(exc))
        qty = -1  # type: ignore[assignment]

    # 解析 unit_price（非负有限 Decimal）
    try:
        unit_price = _parse_unit_price(unit_price_text)
    except ValueError as exc:
        reasons.append(str(exc))
        unit_price = None  # type: ignore[assignment]

    if reasons:
        raise ValueError("；".join(reasons))

    return OrderRecord(
        order_id=order_id,
        shop_id=shop_id,
        order_time=order_time,  # type: ignore[arg-type]
        status=status,
        sku=sku,
        qty=qty,  # type: ignore[arg-type]
        unit_price=unit_price,  # type: ignore[arg-type]
        line_no=line_no,
    )


def _clean(row: dict[str | None, str | None], column: str) -> str:
    value = row.get(column)
    return value.strip() if value is not None else ""


def _parse_order_time(value: str) -> datetime:
    try:
        parsed = datetime.strptime(value, DATETIME_FORMAT)
    except ValueError as exc:
        raise ValueError("order_time 格式非法") from exc
    # 必须能按原格式回填 — 挡掉 2 月 30 号这类 strptime 会自动归一化的情况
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
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("unit_price 非数字") from exc
    if not price.is_finite():
        raise ValueError("unit_price 非有限数字")
    if price < 0:
        raise ValueError("unit_price 不得为负数")
    return price
