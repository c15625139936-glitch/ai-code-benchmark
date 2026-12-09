"""数据模型与解析常量。"""
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import List


# —— 列与值的白名单（供 reader 和 calculator 共用）——

REQUIRED_COLUMNS: List[str] = [
    "order_id",
    "shop_id",
    "order_time",
    "status",
    "sku",
    "qty",
    "unit_price",
]

"""CSV 表头必须包含的全部列，顺序固定见 spec-v1.1 条 1。"""

VALID_STATUSES: set[str] = {"paid", "shipped", "completed", "refunded"}
"""合法订单状态枚举。不在此集合内视为脏数据（行级跳过）。"""

DATETIME_FORMAT: str = "%Y-%m-%d %H:%M:%S"
"""order_time 严格匹配的格式。偏离（如带时区、缺时分秒、不同分隔符）视为非法日期。"""


# —— 数据类 ——

@dataclass(frozen=True)
class OrderRecord:
    """一行已通过校验的订单记录。"""
    order_id: str
    shop_id: str
    order_time: datetime
    status: str
    sku: str
    qty: int
    unit_price: Decimal
    line_no: int
    """在源 CSV 中的行号（1-based，含表头），用于 warning 定位。"""


@dataclass(frozen=True)
class ReadResult:
    """read_orders 的返回值。"""
    orders: List[OrderRecord]
    """成功解析的行。"""
    skipped_count: int
    """被当作行级脏数据跳过的行数。"""
    warnings: List[str] = field(default_factory=list)
    """逐行 warning 文本，stderr 原样输出。"""


# —— 金额常量与聚合结果 ——

MONEY_QUANT = Decimal("0.01")
ZERO_MONEY = Decimal("0")


@dataclass
class ShopSummary:
    """单店铺聚合结果（未格式化）。"""
    shop_id: str
    order_count: int = 0
    """计入 GMV 的订单数（paid/shipped/completed）。"""
    gmv_raw: Decimal = field(default_factory=lambda: Decimal("0"))
    """qty * unit_price 的未汇总金额，汇总后再 quantize。"""
    refund_count: int = 0

    @property
    def avg_order_value_raw(self) -> Decimal:
        if self.order_count == 0:
            return ZERO_MONEY
        return self.gmv_raw / self.order_count

    @property
    def gmv_text(self) -> str:
        return _format_money(self.gmv_raw)

    @property
    def avg_order_value_text(self) -> str:
        return _format_money(self.avg_order_value_raw)


def _format_money(value: Decimal) -> str:
    """ROUND_HALF_UP 到 2 位小数。"""
    return str(value.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP))
