"""店铺级经营汇总计算。

口径来源：spec-v1.1.md 条 2/3/4/5/8 + 本次三条覆盖：
- 时间范围闭区间：start 00:00:00 <= order_time <= end 23:59:59（条 4）
- 先按时间过滤，再按 order_id 去重；order_time 相同时取文件中后出现的一行（条 2 + A1）
- 去重后以该行的 shop_id 归属店铺（覆盖 A18a）
- 店铺集合只由“时间范围内的合法订单”决定，与 --status 无关（覆盖 A15/A3）
- refund_count 按去重后的订单状态统计，不受 --status 影响（条 3 + A5/A6）
- GMV 与单量只计 --status ∩ {paid, shipped, completed}，refunded 永不计入（A4）
- GMV 汇总后 ROUND_HALF_UP 到 2 位；客单价 = 未舍入 GMV / 单量 再舍入（条 5 + 覆盖 A8）
- 排序按未舍入 GMV 降序，平局按 shop_id 字符串升序（条 8 + 覆盖 A8）
"""
from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from typing import Iterable

from .models import ZERO_MONEY, CalculationResult, OrderRecord, ShopSummary

GMV_STATUSES: frozenset[str] = frozenset({"paid", "shipped", "completed"})


def calculate_summaries(
    orders: Iterable[OrderRecord],
    start: date,
    end: date,
    statuses: Iterable[str],
) -> CalculationResult:
    """按时间范围与状态白名单汇总每家店铺的经营指标。

    Args:
        orders: 读取层输出的合法订单（脏数据已被跳过）。
        start: 闭区间起点（含当日 00:00:00）。
        end: 闭区间终点（含当日 23:59:59）。
        statuses: --status 传入的状态白名单。

    Returns:
        CalculationResult；summaries 已按未舍入 GMV 降序、shop_id 升序排好。
    """
    start_at = datetime.combine(start, time.min)
    end_at = datetime.combine(end, time.max)
    gmv_statuses = set(statuses) & GMV_STATUSES

    # 1) 时间过滤 + 同 order_id 去重
    effective: dict[str, OrderRecord] = {}
    duplicate_count = 0
    duplicate_warnings: list[str] = []

    for order in orders:
        if not (start_at <= order.order_time <= end_at):
            continue

        existing = effective.get(order.order_id)
        if existing is None:
            effective[order.order_id] = order
            continue

        duplicate_count += 1
        if order.order_time >= existing.order_time:
            duplicate_warnings.append(
                f"warning: 第 {existing.line_no} 行：订单 {order.order_id} "
                f"被第 {order.line_no} 行覆盖，已忽略"
            )
            effective[order.order_id] = order
        else:
            duplicate_warnings.append(
                f"warning: 第 {order.line_no} 行：订单 {order.order_id} "
                f"与更晚记录重复，已忽略"
            )

    # 2) 聚合到店铺：店铺集合来自时间范围内的全部去重订单，与 --status 无关
    summaries: dict[str, ShopSummary] = {}
    for order in effective.values():
        summary = summaries.setdefault(
            order.shop_id,
            ShopSummary(
                shop_id=order.shop_id,
                order_count=0,
                gmv_raw=ZERO_MONEY,
                refund_count=0,
            ),
        )
        if order.status == "refunded":
            summary.refund_count += 1
        if order.status in gmv_statuses:
            summary.order_count += 1
            summary.gmv_raw += Decimal(order.qty) * order.unit_price

    # 3) 排序：未舍入 GMV 降序 → shop_id 字符串升序
    ordered = sorted(summaries.values(), key=lambda item: (-item.gmv_raw, item.shop_id))
    return CalculationResult(
        summaries=ordered,
        duplicate_count=duplicate_count,
        duplicate_warnings=duplicate_warnings,
    )
