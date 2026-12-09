"""店铺级经营汇总计算。

核心口径（按 prompt.md 业务口径 + spec-v1.1 条 2/3/4/5/8）：
- 时间范围闭区间：start 当日 00:00:00 <= order_time <= end 当日 23:59:59
- 先 reader 层判脏（行级跳过），再对合法订单按 order_id 去重（同 order_time 后出现者覆盖）
- GMV 只计入 paid/shipped/completed 的订单；refunded 不计 GMV，单独计 refund_count
- 金额 = qty * unit_price，汇总后 ROUND_HALF_UP 到 2 位
- 客单价 = GMV / order_count，再 ROUND_HALF_UP 到 2 位；order_count=0 时输出 0.00
- 按 shop_id 分组，GMV 降序，GMV 同则 shop_id 升序
"""
from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal
from typing import Iterable

from .models import OrderRecord, ShopSummary


# 计入 GMV 与单量的状态白名单（refunded 排除，单独计 refund_count）
GMV_STATUSES = {"paid", "shipped", "completed"}


@dataclass(frozen=True)
class CalculationResult:
    """calculate_summaries 的返回值。"""
    summaries: list[ShopSummary]
    """按 GMV 降序、shop_id 升序排好的店铺汇总列表。"""
    duplicate_count: int
    """被去重忽略的行数。"""
    duplicate_warnings: list[str] = field(default_factory=list)
    """逐行去重 warning 文本，stderr 原样输出。"""


def calculate_summaries(
    orders: Iterable[OrderRecord],
    start: date,
    end: date,
    statuses: Iterable[str],
) -> CalculationResult:
    """主计算入口。

    Args:
        orders: reader 层输出的合法订单（脏数据已被跳过）。
        start: 闭区间起点（含）。
        end: 闭区间终点（含当日 23:59:59）。
        statuses: --status 传入的白名单（逗号分隔拆好的 set）。
    """
    selected_statuses = set(statuses)
    start_at = datetime.combine(start, time.min)
    end_inclusive = datetime.combine(end, time.max)  # 23:59:59.999999

    # 1) 时间过滤 + 同 order_id 去重
    effective: dict[str, OrderRecord] = {}
    duplicate_count = 0
    duplicate_warnings: list[str] = []

    for order in orders:
        if not (start_at <= order.order_time <= end_inclusive):
            continue

        existing = effective.get(order.order_id)
        if existing is None:
            effective[order.order_id] = order
        elif order.order_time > existing.order_time:
            duplicate_count += 1
            duplicate_warnings.append(
                f"warning: 第 {existing.line_no} 行：订单 {order.order_id} "
                f"被第 {order.line_no} 行覆盖，已忽略"
            )
            effective[order.order_id] = order
        elif order.order_time == existing.order_time:
            duplicate_count += 1
            duplicate_warnings.append(
                f"warning: 第 {existing.line_no} 行：订单 {order.order_id} "
                f"与第 {order.line_no} 行 order_time 相同，保留后出现的行"
            )
            effective[order.order_id] = order
        else:
            duplicate_count += 1
            duplicate_warnings.append(
                f"warning: 第 {order.line_no} 行：订单 {order.order_id} "
                f"与更晚记录重复，已忽略"
            )

    # 2) 聚合到 shop
    summaries: dict[str, ShopSummary] = {}
    gmv_statuses = selected_statuses & GMV_STATUSES

    for order in effective.values():
        summary = summaries.setdefault(
            order.shop_id,
            ShopSummary(shop_id=order.shop_id),
        )
        # refund_count：时间范围内的 refunded 全算，不受 --status 限制（spec-v1.1 条 3）
        if order.status == "refunded":
            summary.refund_count += 1
        # order_count + GMV：受 --status 约束且 status 在 GMV_STATUSES 内
        if order.status in gmv_statuses:
            summary.order_count += 1
            summary.gmv_raw += Decimal(order.qty) * order.unit_price

    # 3) 排序：GMV 降序 → shop_id 升序
    ordered = sorted(summaries.values(), key=lambda s: (-s.gmv_raw, s.shop_id))

    return CalculationResult(
        summaries=ordered,
        duplicate_count=duplicate_count,
        duplicate_warnings=duplicate_warnings,
    )
