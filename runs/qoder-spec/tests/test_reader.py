"""批 1：读取解析层单测（覆盖正常路径与 spec-v1.1 条 6 的两类错误分层）。"""
from __future__ import annotations

import shutil
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest

from src.errors import UserInputError
from src.models import REQUIRED_COLUMNS
from src.reader import read_orders

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CSV_HEADER = ",".join(REQUIRED_COLUMNS)
DATA_DIR = PROJECT_ROOT / "data"


@pytest.fixture
def tmp_workspace():
    """工作区内的临时目录，避免依赖系统 /tmp。"""
    path = PROJECT_ROOT / "tmp_workspace"
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True)
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


def _write_csv(path: Path, rows: list[str], header: str = CSV_HEADER) -> Path:
    path.write_text("\n".join([header, *rows]) + "\n", encoding="utf-8")
    return path


# ---------- 正常路径 ----------

def test_normal_dataset_reads_all_rows():
    result = read_orders(DATA_DIR / "orders.csv")

    assert len(result.orders) == 24
    assert result.skipped_count == 0
    assert result.warnings == []

    first = result.orders[0]
    assert first.order_id == "SO202611001"
    assert first.shop_id == "S1001"
    assert first.order_time == datetime(2026, 11, 2, 10, 12, 33)
    assert first.status == "paid"
    assert first.sku == "SKU-A01"
    assert first.qty == 2
    assert first.unit_price == Decimal("19.90")
    assert first.line_no == 2


def test_edge_dataset_skips_five_dirty_rows():
    result = read_orders(DATA_DIR / "orders_edge.csv")

    assert result.skipped_count == 5
    assert len(result.warnings) == 5
    for line_no in range(2, 7):
        assert any(f"第 {line_no} 行" in text for text in result.warnings)

    assert [order.order_id for order in result.orders] == ["SO202611905"]
    survivor = result.orders[0]
    assert survivor.status == "paid"
    assert survivor.line_no == 7


# ---------- 空输入 ----------

def test_zero_byte_file_is_valid_empty_input(tmp_workspace):
    path = tmp_workspace / "empty.csv"
    path.write_bytes(b"")

    result = read_orders(path)

    assert result.orders == []
    assert result.skipped_count == 0
    assert result.warnings == []


def test_header_only_file_returns_no_orders(tmp_workspace):
    path = _write_csv(tmp_workspace / "header-only.csv", [])

    result = read_orders(path)

    assert result.orders == []
    assert result.skipped_count == 0


# ---------- 文件级错误（退出码 2 由 CLI 层映射） ----------

def test_missing_file_raises_user_input_error(tmp_workspace):
    with pytest.raises(UserInputError, match="不存在"):
        read_orders(tmp_workspace / "nope.csv")


def test_directory_path_raises_user_input_error(tmp_workspace):
    with pytest.raises(UserInputError, match="不是普通文件"):
        read_orders(tmp_workspace)


def test_missing_required_column_raises_user_input_error(tmp_workspace):
    path = tmp_workspace / "missing-col.csv"
    path.write_text("order_id,shop_id,order_time,status,sku,qty\nO1,S1,2026-11-02 10:00:00,paid,SKU-A,1\n", encoding="utf-8")

    with pytest.raises(UserInputError, match="缺少必填列：unit_price"):
        read_orders(path)


def test_non_utf8_file_raises_user_input_error(tmp_workspace):
    path = tmp_workspace / "gbk.csv"
    path.write_bytes(CSV_HEADER.encode("utf-8") + b"\nO1,S1,2026-11-02 10:00:00,paid,SKU-A,1,\xd5\xcb\xba\xd7\n")

    with pytest.raises(UserInputError, match="UTF-8"):
        read_orders(path)


# ---------- 行级脏数据（跳过 + warning） ----------

@pytest.mark.parametrize(
    ("row", "reason"),
    [
        ("O1,S1,2026/13/01 10:00:00,paid,SKU-A,1,10.00", "order_time 格式非法"),
        ("O1,S1,2026-02-30 10:00:00,paid,SKU-A,1,10.00", "order_time 格式非法"),
        ("O1,S1,2026-11-02 10:00:00,UNKNOWN,SKU-A,1,10.00", "status 非法：UNKNOWN"),
        ("O1,S1,2026-11-02 10:00:00,,SKU-A,1,10.00", "status 非法：空"),
        ("O1,S1,2026-11-02 10:00:00,paid,SKU-A,-2,10.00", "qty 必须大于 0"),
        ("O1,S1,2026-11-02 10:00:00,paid,SKU-A,0,10.00", "qty 必须大于 0"),
        ("O1,S1,2026-11-02 10:00:00,paid,SKU-A,2.5,10.00", "qty 非整数"),
        ("O1,S1,2026-11-02 10:00:00,paid,SKU-A,,10.00", "qty 非整数"),
        ("O1,S1,2026-11-02 10:00:00,paid,SKU-A,1,", "unit_price 为空"),
        ("O1,S1,2026-11-02 10:00:00,paid,SKU-A,1,abc", "unit_price 非数字"),
        ("O1,S1,2026-11-02 10:00:00,paid,SKU-A,1,-10.00", "unit_price 不得为负数"),
        ("O1,S1,2026-11-02 10:00:00,paid,SKU-A,1,NaN", "unit_price 非有限数字"),
        (",S1,2026-11-02 10:00:00,paid,SKU-A,1,10.00", "order_id 为空"),
        ("O1,,2026-11-02 10:00:00,paid,SKU-A,1,10.00", "shop_id 为空"),
        ("O1,S1,2026-11-02 10:00:00,paid,SKU-A,1", "字段数不足"),
    ],
)
def test_dirty_row_is_skipped_with_warning(tmp_workspace, row, reason):
    path = _write_csv(tmp_workspace / "dirty.csv", [row])

    result = read_orders(path)

    assert result.orders == []
    assert result.skipped_count == 1
    assert len(result.warnings) == 1
    assert "第 2 行" in result.warnings[0]
    assert reason in result.warnings[0]


def test_all_reasons_of_one_row_are_reported_together(tmp_workspace):
    path = _write_csv(
        tmp_workspace / "multi.csv",
        ["O1,S1,2026/13/01 10:00:00,UNKNOWN,SKU-A,-1,abc"],
    )

    result = read_orders(path)

    assert result.skipped_count == 1
    warning = result.warnings[0]
    assert "order_time 格式非法" in warning
    assert "status 非法：UNKNOWN" in warning
    assert "qty 必须大于 0" in warning
    assert "unit_price 非数字" in warning


def test_dirty_row_does_not_stop_following_rows(tmp_workspace):
    path = _write_csv(
        tmp_workspace / "mixed.csv",
        [
            "O1,S1,2026-11-02 10:00:00,paid,SKU-A,1,10.00",
            "O2,S1,2026/13/01 10:00:00,paid,SKU-A,1,10.00",
            "O3,S1,2026-11-03 10:00:00,shipped,SKU-A,2,20.00",
        ],
    )

    result = read_orders(path)

    assert [order.order_id for order in result.orders] == ["O1", "O3"]
    assert result.skipped_count == 1
    assert result.warnings[0].startswith("warning: 第 3 行跳过：")


# ---------- 编码与表头容错 ----------

def test_bom_is_tolerated(tmp_workspace):
    path = tmp_workspace / "bom.csv"
    path.write_bytes(
        b"\xef\xbb\xbf"
        + (CSV_HEADER + "\nO1,S1,2026-11-02 10:00:00,paid,SKU-A,1,10.00\n").encode("utf-8")
    )

    result = read_orders(path)

    assert len(result.orders) == 1
    assert result.orders[0].order_id == "O1"


def test_header_and_value_whitespace_is_tolerated(tmp_workspace):
    path = tmp_workspace / "spaces.csv"
    path.write_text(
        " order_id , shop_id , order_time , status , sku , qty , unit_price \n"
        " O1 , S1 , 2026-11-02 10:00:00 , paid , SKU-A , 1 , 10.00 \n",
        encoding="utf-8",
    )

    result = read_orders(path)

    assert result.skipped_count == 0
    assert result.orders[0].order_id == "O1"
    assert result.orders[0].status == "paid"
    assert result.orders[0].unit_price == Decimal("10.00")


def test_extra_columns_are_ignored(tmp_workspace):
    path = _write_csv(
        tmp_workspace / "extra.csv",
        ["O1,S1,2026-11-02 10:00:00,paid,SKU-A,1,10.00,note"],
        header=CSV_HEADER + ",remark",
    )

    result = read_orders(path)

    assert result.skipped_count == 0
    assert len(result.orders) == 1
