from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Iterable

from .models import OrderRecord, ShopSummary

GMV_STATUSES = {"paid", "shipped", "completed"}


@dataclass(frozen=True)
class CalculationResult:
    summaries: list[ShopSummary]
    duplicate_count: int
    duplicate_warnings: list[str]


def calculate_summaries(
    orders: Iterable[OrderRecord],
    start: date,
    end: date,
    statuses: Iterable[str],
) -> CalculationResult:
    selected_statuses = set(statuses)
    start_at = datetime.combine(start, time.min)
    end_exclusive = datetime.combine(end + timedelta(days=1), time.min)

    effective: dict[str, OrderRecord] = {}
    duplicate_count = 0
    duplicate_warnings: list[str] = []

    for order in orders:
        if not (start_at <= order.order_time < end_exclusive):
            continue

        existing = effective.get(order.order_id)
        if existing is None:
            effective[order.order_id] = order
        elif order.order_time >= existing.order_time:
            duplicate_count += 1
            duplicate_warnings.append(
                f"warning: 第 {existing.line_no} 行：订单 {order.order_id} 被第 {order.line_no} 行覆盖，已忽略"
            )
            effective[order.order_id] = order
        else:
            duplicate_count += 1
            duplicate_warnings.append(
                f"warning: 第 {order.line_no} 行：订单 {order.order_id} 与更晚记录重复，已忽略"
            )

    summaries: dict[str, ShopSummary] = {}
    gmv_statuses = selected_statuses & GMV_STATUSES

    for order in effective.values():
        summary = summaries.setdefault(
            order.shop_id,
            ShopSummary(
                shop_id=order.shop_id,
                order_count=0,
                gmv_raw=Decimal("0"),
                refund_count=0,
            ),
        )
        if order.status == "refunded":
            summary.refund_count += 1
        if order.status in gmv_statuses:
            summary.order_count += 1
            summary.gmv_raw += Decimal(order.qty) * order.unit_price

    ordered = sorted(summaries.values(), key=lambda item: (-item.gmv_raw, item.shop_id))
    return CalculationResult(ordered, duplicate_count, duplicate_warnings)
