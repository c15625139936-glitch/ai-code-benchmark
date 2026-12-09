from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

MONEY_QUANT = Decimal("0.01")
ZERO_MONEY = Decimal("0")


@dataclass(frozen=True)
class OrderRecord:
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
    orders: list[OrderRecord]
    skipped_count: int
    warnings: list[str]


@dataclass
class ShopSummary:
    shop_id: str
    order_count: int
    gmv_raw: Decimal
    refund_count: int

    @property
    def avg_order_value_raw(self: "ShopSummary") -> Decimal:
        if self.order_count == 0:
            return ZERO_MONEY
        return self.gmv_raw / self.order_count

    @property
    def gmv_text(self: "ShopSummary") -> str:
        return format_money(self.gmv_raw)

    @property
    def avg_order_value_text(self: "ShopSummary") -> str:
        return format_money(self.avg_order_value_raw)


def format_money(value: Decimal) -> str:
    return str(value.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP))
