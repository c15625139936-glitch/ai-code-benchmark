"""批 2：汇总计算层单测（口径来自 spec-v1.1 + 本次三条覆盖）。"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from src.calculator import calculate_summaries
from src.models import OrderRecord
from src.reader import read_orders

PROJECT_ROOT = Path(__file__).resolve().parents[1]
START = date(2026, 11, 1)
END = date(2026, 11, 30)
DEFAULT_STATUSES = {"paid", "shipped", "completed"}


def _order(
    order_id: str,
    shop_id: str,
    order_time: str,
    status: str,
    qty: int = 1,
    price: str = "10.00",
    line_no: int = 2,
) -> OrderRecord:
    return OrderRecord(
        order_id=order_id,
        shop_id=shop_id,
        order_time=datetime.strptime(order_time, "%Y-%m-%d %H:%M:%S"),
        status=status,
        sku="SKU-A",
        qty=qty,
        unit_price=Decimal(price),
        line_no=line_no,
    )


def _rows(result) -> list[tuple]:
    return [
        (
            summary.shop_id,
            summary.order_count,
            summary.gmv_text,
            summary.avg_order_value_text,
            summary.refund_count,
        )
        for summary in result.summaries
    ]


# ---------- 数据集基准 ----------

def test_normal_dataset_matches_expected_report():
    read_result = read_orders(PROJECT_ROOT / "data" / "orders.csv")

    result = calculate_summaries(read_result.orders, START, END, DEFAULT_STATUSES)

    assert _rows(result) == [
        ("S1006", 5, "418.00", "83.60", 0),
        ("S1004", 4, "415.00", "103.75", 1),
        ("S1005", 3, "273.20", "91.07", 1),
        ("S1003", 3, "220.00", "73.33", 1),
        ("S1001", 3, "139.40", "46.47", 0),
        ("S1002", 2, "109.30", "54.65", 1),
    ]
    assert result.duplicate_count == 0
    assert result.duplicate_warnings == []


def test_edge_dataset_keeps_only_surviving_row():
    read_result = read_orders(PROJECT_ROOT / "data" / "orders_edge.csv")

    result = calculate_summaries(read_result.orders, START, END, DEFAULT_STATUSES)

    assert _rows(result) == [("S1003", 1, "12.50", "12.50", 0)]
    assert result.duplicate_count == 0


# ---------- 去重（条 2 + A1 + A18a） ----------

def test_dedup_latest_status_wins():
    orders = [
        _order("O1", "S1", "2026-11-02 10:00:00", "paid", line_no=2),
        _order("O1", "S1", "2026-11-03 10:00:00", "refunded", line_no=3),
    ]

    result = calculate_summaries(orders, START, END, DEFAULT_STATUSES)

    assert _rows(result) == [("S1", 0, "0.00", "0.00", 1)]
    assert result.duplicate_count == 1
    assert "第 2 行" in result.duplicate_warnings[0]
    assert "第 3 行" in result.duplicate_warnings[0]


def test_dedup_equal_time_keeps_later_row():
    orders = [
        _order("O1", "S1", "2026-11-02 10:00:00", "paid", price="10.00", line_no=2),
        _order("O1", "S1", "2026-11-02 10:00:00", "shipped", price="20.00", line_no=3),
    ]

    result = calculate_summaries(orders, START, END, DEFAULT_STATUSES)

    assert _rows(result) == [("S1", 1, "20.00", "20.00", 0)]
    assert result.duplicate_count == 1


def test_dedup_ignores_older_row_arriving_later():
    orders = [
        _order("O1", "S1", "2026-11-03 10:00:00", "shipped", price="20.00", line_no=2),
        _order("O1", "S1", "2026-11-02 10:00:00", "paid", price="10.00", line_no=3),
    ]

    result = calculate_summaries(orders, START, END, DEFAULT_STATUSES)

    assert _rows(result) == [("S1", 1, "20.00", "20.00", 0)]
    assert result.duplicate_count == 1
    assert "第 3 行" in result.duplicate_warnings[0]


def test_same_order_id_uses_latest_row_shop_id():
    orders = [
        _order("O1", "S1", "2026-11-02 10:00:00", "paid", price="10.00", line_no=2),
        _order("O1", "S2", "2026-11-03 10:00:00", "paid", price="20.00", line_no=3),
    ]

    result = calculate_summaries(orders, START, END, DEFAULT_STATUSES)

    assert _rows(result) == [("S2", 1, "20.00", "20.00", 0)]
    assert [summary.shop_id for summary in result.summaries] == ["S2"]


# ---------- 时间闭区间（条 4） ----------

def test_time_range_is_closed_interval():
    orders = [
        _order("O1", "S1", "2026-11-01 00:00:00", "paid", line_no=2),
        _order("O2", "S1", "2026-11-30 23:59:59", "paid", line_no=3),
        _order("O3", "S1", "2026-10-31 23:59:59", "paid", line_no=4),
        _order("O4", "S1", "2026-12-01 00:00:00", "paid", line_no=5),
    ]

    result = calculate_summaries(orders, START, END, DEFAULT_STATUSES)

    assert _rows(result) == [("S1", 2, "20.00", "10.00", 0)]


def test_start_after_end_returns_no_summaries():
    orders = [_order("O1", "S1", "2026-11-02 10:00:00", "paid")]

    result = calculate_summaries(orders, date(2026, 11, 30), date(2026, 11, 1), DEFAULT_STATUSES)

    assert result.summaries == []
    assert result.duplicate_count == 0


# ---------- 店铺集合与 --status 作用域（覆盖 A15/A3、条 3、A4） ----------

def test_shop_set_is_independent_of_status():
    read_result = read_orders(PROJECT_ROOT / "data" / "orders.csv")

    result = calculate_summaries(read_result.orders, START, END, {"refunded"})

    assert len(result.summaries) == 6
    assert _rows(result) == [
        ("S1001", 0, "0.00", "0.00", 0),
        ("S1002", 0, "0.00", "0.00", 1),
        ("S1003", 0, "0.00", "0.00", 1),
        ("S1004", 0, "0.00", "0.00", 1),
        ("S1005", 0, "0.00", "0.00", 1),
        ("S1006", 0, "0.00", "0.00", 0),
    ]


def test_refund_count_ignores_status():
    orders = [
        _order("O1", "S1", "2026-11-02 10:00:00", "paid", qty=2, price="5.00", line_no=2),
        _order("O2", "S1", "2026-11-03 10:00:00", "refunded", price="5.00", line_no=3),
    ]

    paid = calculate_summaries(orders, START, END, {"paid"})
    shipped = calculate_summaries(orders, START, END, {"shipped"})

    assert _rows(paid) == [("S1", 1, "10.00", "10.00", 1)]
    assert _rows(shipped) == [("S1", 0, "0.00", "0.00", 1)]


def test_refund_count_is_order_level():
    orders = [
        _order("O1", "S1", "2026-11-02 10:00:00", "refunded", line_no=2),
        _order("O1", "S1", "2026-11-03 10:00:00", "refunded", line_no=3),
    ]

    result = calculate_summaries(orders, START, END, DEFAULT_STATUSES)

    assert _rows(result) == [("S1", 0, "0.00", "0.00", 1)]
    assert result.duplicate_count == 1


def test_refund_count_uses_post_dedup_status():
    later_paid = [
        _order("O1", "S1", "2026-11-02 10:00:00", "refunded", line_no=2),
        _order("O1", "S1", "2026-11-03 10:00:00", "paid", line_no=3),
    ]
    later_refunded = [
        _order("O1", "S1", "2026-11-02 10:00:00", "paid", line_no=2),
        _order("O1", "S1", "2026-11-03 10:00:00", "refunded", line_no=3),
    ]

    assert _rows(calculate_summaries(later_paid, START, END, DEFAULT_STATUSES)) == [
        ("S1", 1, "10.00", "10.00", 0)
    ]
    assert _rows(calculate_summaries(later_refunded, START, END, DEFAULT_STATUSES)) == [
        ("S1", 0, "0.00", "0.00", 1)
    ]


def test_refunded_never_enters_gmv_even_if_requested():
    orders = [_order("O1", "S1", "2026-11-02 10:00:00", "refunded", price="99.00")]

    result = calculate_summaries(orders, START, END, {"refunded"})

    assert _rows(result) == [("S1", 0, "0.00", "0.00", 1)]


# ---------- 舍入与排序（条 5/8 + 覆盖 A8） ----------

def test_gmv_is_rounded_after_summation():
    orders = [
        _order("O1", "S1", "2026-11-02 10:00:00", "paid", price="0.004", line_no=2),
        _order("O2", "S1", "2026-11-03 10:00:00", "paid", price="0.004", line_no=3),
    ]

    result = calculate_summaries(orders, START, END, DEFAULT_STATUSES)

    # 逐行舍入会得到 0.00；汇总后舍入为 0.01（spec 条 5 优先于 prompt.md:19）
    assert _rows(result) == [("S1", 2, "0.01", "0.00", 0)]


def test_avg_order_value_uses_unrounded_gmv():
    orders = [
        _order("O1", "S1", "2026-11-02 10:00:00", "paid", price="10.004", line_no=2),
        _order("O2", "S1", "2026-11-03 10:00:00", "paid", price="0.001", line_no=3),
    ]

    result = calculate_summaries(orders, START, END, DEFAULT_STATUSES)

    # 原始 GMV = 10.005 → gmv 10.01；客单价 = 10.005 / 2 = 5.0025 → 5.00
    # 若先舍入再除：10.01 / 2 = 5.005 → 5.01（覆盖 A8 要求避免二次舍入）
    assert _rows(result) == [("S1", 2, "10.01", "5.00", 0)]


def test_sort_uses_unrounded_gmv_then_shop_id():
    orders = [
        _order("O1", "S2", "2026-11-02 10:00:00", "paid", price="0.007", line_no=2),
        _order("O2", "S1", "2026-11-03 10:00:00", "paid", price="0.008", line_no=3),
        _order("O3", "S3", "2026-11-04 10:00:00", "paid", price="0.008", line_no=4),
    ]

    result = calculate_summaries(orders, START, END, DEFAULT_STATUSES)

    # 三者舍入后都是 0.01；按未舍入值排序应为 S1(0.008) → S3(0.008) → S2(0.007)
    assert _rows(result) == [
        ("S1", 1, "0.01", "0.01", 0),
        ("S3", 1, "0.01", "0.01", 0),
        ("S2", 1, "0.01", "0.01", 0),
    ]


def test_zero_order_count_outputs_zero_avg():
    orders = [_order("O1", "S1", "2026-11-02 10:00:00", "refunded", price="99.00")]

    result = calculate_summaries(orders, START, END, DEFAULT_STATUSES)

    assert _rows(result) == [("S1", 0, "0.00", "0.00", 1)]


def test_empty_orders_returns_no_summaries():
    result = calculate_summaries([], START, END, DEFAULT_STATUSES)

    assert result.summaries == []
    assert result.duplicate_count == 0
    assert result.duplicate_warnings == []
