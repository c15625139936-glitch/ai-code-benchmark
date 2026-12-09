import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .errors import UserInputError
from .models import OrderRecord, ReadResult

REQUIRED_COLUMNS = [
    "order_id",
    "shop_id",
    "order_time",
    "status",
    "sku",
    "qty",
    "unit_price",
]
VALID_STATUSES = {"paid", "shipped", "completed", "refunded"}
DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"


def read_orders(path: Path) -> ReadResult:
    path = Path(path)
    if not path.exists() or not path.is_file():
        raise UserInputError(f"输入文件不存在或不是普通文件：{path}")

    try:
        if path.stat().st_size == 0:
            return ReadResult([], 0, [])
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

            normalized = [name.strip() if name is not None else name for name in reader.fieldnames]
            reader.fieldnames = normalized
            missing = [column for column in REQUIRED_COLUMNS if column not in normalized]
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

    return ReadResult(orders, skipped_count, warnings)


def _parse_row(row: dict[str | None, str | None], line_no: int) -> OrderRecord:
    reasons: list[str] = []

    if any(row.get(column) is None for column in REQUIRED_COLUMNS):
        reasons.append("字段数不足")
        raise ValueError("；".join(reasons))

    order_id = _clean(row, "order_id")
    shop_id = _clean(row, "shop_id")
    order_time_text = _clean(row, "order_time")
    status = _clean(row, "status")
    sku = _clean(row, "sku")
    qty_text = _clean(row, "qty")
    unit_price_text = _clean(row, "unit_price")

    if not order_id:
        reasons.append("order_id 为空")
    if not shop_id:
        reasons.append("shop_id 为空")

    if status not in VALID_STATUSES:
        reasons.append(f"status 非法：{status or '空'}")

    try:
        order_time = _parse_order_time(order_time_text)
    except ValueError as exc:
        reasons.append(str(exc))
        order_time = None

    try:
        qty = _parse_qty(qty_text)
    except ValueError as exc:
        reasons.append(str(exc))
        qty = None

    try:
        unit_price = _parse_unit_price(unit_price_text)
    except ValueError as exc:
        reasons.append(str(exc))
        unit_price = None

    if reasons:
        raise ValueError("；".join(reasons))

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
    return value.strip() if value is not None else ""


def _parse_order_time(value: str) -> datetime:
    try:
        parsed = datetime.strptime(value, DATETIME_FORMAT)
    except ValueError as exc:
        raise ValueError("order_time 格式非法") from exc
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
    try:
        unit_price = Decimal(value)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("unit_price 非数字") from exc
    if not unit_price.is_finite():
        raise ValueError("unit_price 非有限数字")
    if unit_price < 0:
        raise ValueError("unit_price 不得为负数")
    return unit_price
