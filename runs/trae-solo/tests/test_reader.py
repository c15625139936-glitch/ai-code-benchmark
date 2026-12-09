"""批 1 — reader 层与错误类型单元测试。

仅覆盖 read_orders 与错误分层；去重、汇总、CLI 分别留到批 2/3。
"""
import sys
from pathlib import Path

import pytest

# 让 src 包可被 pytest 发现（运行方式: pytest 从 runs/trae-solo/ 执行）
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from src.errors import UserInputError
from src.reader import read_orders


DATA = ROOT / "data"


# ---------------------------------------------------------------------------
# 文件级错误
# ---------------------------------------------------------------------------

def test_file_not_exists(tmp_path):
    with pytest.raises(UserInputError) as excinfo:
        read_orders(tmp_path / "no_such.csv")
    assert "不存在" in str(excinfo.value)


def test_missing_required_column(tmp_path):
    csv = tmp_path / "bad.csv"
    csv.write_text("order_id,shop_id\nA1,S1\n", encoding="utf-8")
    with pytest.raises(UserInputError) as excinfo:
        read_orders(csv)
    assert "缺少必填列" in str(excinfo.value)
    # 必须点名缺少的列
    assert "order_time" in str(excinfo.value)


def test_empty_file(tmp_path):
    csv = tmp_path / "empty.csv"
    csv.write_text("", encoding="utf-8")
    result = read_orders(csv)
    assert result.orders == []
    assert result.skipped_count == 0
    assert result.warnings == []


def test_missing_header(tmp_path):
    """非零字节但只有空行 — 相当于必填列全缺，应报 UserInputError（退出码 2）。"""
    csv = tmp_path / "no_header.csv"
    csv.write_text("\n", encoding="utf-8")
    with pytest.raises(UserInputError) as excinfo:
        read_orders(csv)
    assert "缺少必填列" in str(excinfo.value)


def test_bom_and_space_header(tmp_path):
    """UTF-8 BOM 与表头前后空格应都被兼容。"""
    csv = tmp_path / "bom.csv"
    csv.write_text(
        "\ufefforder_id , shop_id , order_time , status , sku , qty , unit_price\n"
        "SO1,S1,2026-11-01 10:00:00,paid,A,1,9.90\n",
        encoding="utf-8",
    )
    result = read_orders(csv)
    assert result.skipped_count == 0
    assert len(result.orders) == 1
    assert result.orders[0].order_id == "SO1"
    assert result.orders[0].shop_id == "S1"


# ---------------------------------------------------------------------------
# 正常解析
# ---------------------------------------------------------------------------

def test_orders_csv_all_valid():
    result = read_orders(DATA / "orders.csv")
    # orders.csv 每行都是干净的
    assert result.skipped_count == 0
    assert len(result.orders) == 24


# ---------------------------------------------------------------------------
# 行级脏数据（orders_edge.csv 六条，五条脏 + 一条 order_time 重复）
# ---------------------------------------------------------------------------

def test_orders_edge_skips_dirty_rows():
    result = read_orders(DATA / "orders_edge.csv")
    # 七条行里：
    # L2 order_time 2026/13/01 非法
    # L3 status UNKNOWN
    # L4 qty -2
    # L5 unit_price 空
    # L6 status 空字符串
    # L7 干净 — 应被保留
    assert len(result.orders) == 1
    assert result.orders[0].line_no == 7
    assert result.orders[0].order_id == "SO202611905"
    assert result.orders[0].status == "paid"

    # 五轮 warning
    assert result.skipped_count == 5
    assert len(result.warnings) == 5
    # warning 都带 "第 N 行跳过"
    for msg in result.warnings:
        assert "跳过" in msg


def test_illegal_datetime_month_out_of_range(tmp_path):
    csv = tmp_path / "bad_date.csv"
    csv.write_text(
        "order_id,shop_id,order_time,status,sku,qty,unit_price\n"
        "SO1,S1,2026/13/01 10:00:00,paid,A,1,9.90\n",
        encoding="utf-8",
    )
    result = read_orders(csv)
    assert result.skipped_count == 1
    assert "order_time" in result.warnings[0]


def test_datetime_without_time_component(tmp_path):
    """不带时分秒的日期 — 严格 DATETIME_FORMAT 应判非法。"""
    csv = tmp_path / "no_time.csv"
    csv.write_text(
        "order_id,shop_id,order_time,status,sku,qty,unit_price\n"
        "SO1,S1,2026-11-01,paid,A,1,9.90\n",
        encoding="utf-8",
    )
    result = read_orders(csv)
    assert result.skipped_count == 1


def test_datetime_feb30_rejected(tmp_path):
    """2 月 30 号：strptime 会归一化成 3 月 2 号，我们用回填检查挡掉。"""
    csv = tmp_path / "feb30.csv"
    csv.write_text(
        "order_id,shop_id,order_time,status,sku,qty,unit_price\n"
        "SO1,S1,2026-02-30 10:00:00,paid,A,1,9.90\n",
        encoding="utf-8",
    )
    result = read_orders(csv)
    assert result.skipped_count == 1


def test_qty_zero_and_negative(tmp_path):
    csv = tmp_path / "qty_bad.csv"
    csv.write_text(
        "order_id,shop_id,order_time,status,sku,qty,unit_price\n"
        "SO1,S1,2026-11-01 10:00:00,paid,A,0,9.90\n"
        "SO2,S1,2026-11-01 10:00:00,paid,A,-1,9.90\n",
        encoding="utf-8",
    )
    result = read_orders(csv)
    assert result.skipped_count == 2


def test_unit_price_negative(tmp_path):
    csv = tmp_path / "neg_price.csv"
    csv.write_text(
        "order_id,shop_id,order_time,status,sku,qty,unit_price\n"
        "SO1,S1,2026-11-01 10:00:00,paid,A,1,-5.00\n",
        encoding="utf-8",
    )
    result = read_orders(csv)
    assert result.skipped_count == 1


def test_unit_price_non_numeric(tmp_path):
    csv = tmp_path / "nonnum.csv"
    csv.write_text(
        "order_id,shop_id,order_time,status,sku,qty,unit_price\n"
        "SO1,S1,2026-11-01 10:00:00,paid,A,1,abc\n",
        encoding="utf-8",
    )
    result = read_orders(csv)
    assert result.skipped_count == 1


def test_unit_price_scientific_notation_accepted(tmp_path):
    """1e2 对 Decimal 是合法的，不应被判脏。"""
    csv = tmp_path / "sci.csv"
    csv.write_text(
        "order_id,shop_id,order_time,status,sku,qty,unit_price\n"
        "SO1,S1,2026-11-01 10:00:00,paid,A,1,1e2\n",
        encoding="utf-8",
    )
    result = read_orders(csv)
    assert result.skipped_count == 0
    from decimal import Decimal
    assert result.orders[0].unit_price == Decimal("1e2")


def test_order_id_empty_skipped(tmp_path):
    csv = tmp_path / "no_id.csv"
    csv.write_text(
        "order_id,shop_id,order_time,status,sku,qty,unit_price\n"
        ",S1,2026-11-01 10:00:00,paid,A,1,9.90\n",
        encoding="utf-8",
    )
    result = read_orders(csv)
    assert result.skipped_count == 1
    assert "order_id 为空" in result.warnings[0]


# ---------------------------------------------------------------------------
# 行号定位
# ---------------------------------------------------------------------------

def test_line_no_uses_csv_line_number(tmp_path):
    csv = tmp_path / "lines.csv"
    csv.write_text(
        "order_id,shop_id,order_time,status,sku,qty,unit_price\n"
        "SO1,S1,2026-11-01 10:00:00,paid,A,1,9.90\n"
        "SO2,S1,2026-11-02 10:00:00,paid,A,1,9.90\n",
        encoding="utf-8",
    )
    result = read_orders(csv)
    assert [o.line_no for o in result.orders] == [2, 3]
