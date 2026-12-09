"""共享常量与数据模型。"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

REQUIRED_COLUMNS: tuple[str, ...] = (
    "order_id",
    "shop_id",
    "order_time",
    "status",
    "sku",
    "qty",
    "unit_price",
)
VALID_STATUSES: frozenset[str] = frozenset({"paid", "shipped", "completed", "refunded"})
DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"

MONEY_QUANT = Decimal("0.01")
ZERO_MONEY = Decimal("0")


def format_money(value: Decimal) -> str:
    """按 ROUND_HALF_UP 量化到 2 位小数并转成字符串（spec-v1.1 条 5）。"""
    return str(value.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class OrderRecord:
    """一行通过校验的订单明细。"""

    order_id: str
    shop_id: str
    order_time: datetime
    status: str
    sku: str
    qty: int
    unit_price: Decimal
    line_no: int


@dataclass(frozen=True)
class ReadResult:
    """读取层输出：合法订单 + 行级跳过统计。"""

    orders: list[OrderRecord]
    skipped_count: int
    warnings: list[str]


@dataclass
class ShopSummary:
    """单家店铺的汇总结果，gmv_raw 为未舍入的原始累加值。"""

    shop_id: str
    order_count: int
    gmv_raw: Decimal
    refund_count: int

    @property
    def gmv(self) -> Decimal:
        """汇总后 ROUND_HALF_UP 到 2 位（spec-v1.1 条 5）。"""
        return self.gmv_raw.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)

    @property
    def avg_order_value(self) -> Decimal:
        """客单价 = 未舍入的 GMV / 单量，再 ROUND_HALF_UP 到 2 位；单量为 0 时为 0.00。

        除法用未舍入的 gmv_raw，避免“先舍入再除”带来的二次舍入偏差（覆盖 A8）。
        """
        if self.order_count == 0:
            return ZERO_MONEY.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)
        return (self.gmv_raw / self.order_count).quantize(
            MONEY_QUANT, rounding=ROUND_HALF_UP
        )

    @property
    def gmv_text(self) -> str:
        return format_money(self.gmv)

    @property
    def avg_order_value_text(self) -> str:
        return format_money(self.avg_order_value)


@dataclass(frozen=True)
class CalculationResult:
    """计算层输出：排好序的店铺汇总 + 去重统计。"""

    summaries: list[ShopSummary]
    duplicate_count: int
    duplicate_warnings: list[str]
