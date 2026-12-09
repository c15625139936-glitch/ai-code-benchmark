import csv
import shutil
import subprocess
import sys
import tempfile
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pytest

from src.calculator import calculate_summaries
from src.errors import UserInputError
from src.export import parse_date, parse_statuses
from src.models import OrderRecord, ShopSummary, format_money
from src.reader import read_orders
from src.writer import write_report

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CSV_HEADER = "order_id,shop_id,order_time,status,sku,qty,unit_price"
REPORT_HEADER = "shop_id,order_count,gmv,avg_order_value,refund_count"


@pytest.fixture
def tmp_workspace():
    path = Path(tempfile.mkdtemp(prefix=".pytest-", dir=PROJECT_ROOT))
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


def _write_csv(path: Path, rows: list[str]) -> None:
    path.write_text("\n".join([CSV_HEADER, *rows]) + "\n", encoding="utf-8")


def _summary_rows(result):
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


def _run_cli(input_path: Path, start: str, end: str, status: str, out_path: Path):
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "src.export",
            "--input",
            str(input_path),
            "--start",
            start,
            "--end",
            end,
            "--status",
            status,
            "--out",
            str(out_path),
        ],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
    )


def test_empty_file(tmp_workspace):
    input_path = tmp_workspace / "empty.csv"
    input_path.write_bytes(b"")

    result = read_orders(input_path)

    assert result.orders == []
    assert result.skipped_count == 0
    assert result.warnings == []


def test_normal_report():
    read_result = read_orders(PROJECT_ROOT / "data" / "orders.csv")

    result = calculate_summaries(
        read_result.orders,
        date(2026, 11, 1),
        date(2026, 11, 30),
        {"paid", "shipped", "completed"},
    )

    assert _summary_rows(result) == [
        ("S1006", 5, "418.00", "83.60", 0),
        ("S1004", 4, "415.00", "103.75", 1),
        ("S1005", 3, "273.20", "91.07", 1),
        ("S1003", 3, "220.00", "73.33", 1),
        ("S1001", 3, "139.40", "46.47", 0),
        ("S1002", 2, "109.30", "54.65", 1),
    ]


def test_dedupe_latest_status(tmp_workspace):
    input_path = tmp_workspace / "dedupe.csv"
    _write_csv(
        input_path,
        [
            "O1,S1,2026-11-02 10:00:00,paid,SKU-A,1,10.00",
            "O1,S1,2026-11-03 10:00:00,refunded,SKU-A,1,10.00",
        ],
    )
    read_result = read_orders(input_path)

    result = calculate_summaries(
        read_result.orders,
        date(2026, 11, 1),
        date(2026, 11, 30),
        {"paid", "shipped", "completed"},
    )

    assert _summary_rows(result) == [("S1", 0, "0.00", "0.00", 1)]
    assert result.duplicate_count == 1
    assert "第 2 行" in result.duplicate_warnings[0]


def test_empty_file_cli(tmp_workspace):
    input_path = tmp_workspace / "empty.csv"
    input_path.write_bytes(b"")
    out_path = tmp_workspace / "nested" / "report.csv"

    completed = _run_cli(
        input_path, "2026-11-01", "2026-11-30", "paid", out_path
    )

    assert completed.returncode == 0
    assert "无有效订单" in completed.stderr
    assert "Traceback" not in completed.stderr
    assert out_path.read_text(encoding="utf-8") == REPORT_HEADER + "\n"


def test_invalid_start_date(tmp_workspace):
    out_path = tmp_workspace / "invalid-date.csv"

    completed = _run_cli(
        PROJECT_ROOT / "data" / "orders.csv",
        "2026/13/01",
        "2026-11-30",
        "paid",
        out_path,
    )

    assert completed.returncode == 2
    assert "错误" in completed.stderr
    assert "Traceback" not in completed.stderr


def test_unknown_status_param(tmp_workspace):
    out_path = tmp_workspace / "unknown-status.csv"

    completed = _run_cli(
        PROJECT_ROOT / "data" / "orders.csv",
        "2026-11-01",
        "2026-11-30",
        "UNKNOWN",
        out_path,
    )

    assert completed.returncode == 2
    assert "错误" in completed.stderr
    assert "Traceback" not in completed.stderr


def test_row_level_dirty_data(tmp_workspace):
    out_path = tmp_workspace / "edge.csv"

    completed = _run_cli(
        PROJECT_ROOT / "data" / "orders_edge.csv",
        "2026-11-01",
        "2026-11-30",
        "paid,shipped,completed",
        out_path,
    )

    assert completed.returncode == 0
    assert "Traceback" not in completed.stderr
    for line_no in range(2, 7):
        assert f"第 {line_no} 行" in completed.stderr
    assert "共跳过 5 行" in completed.stderr
    assert out_path.read_text(encoding="utf-8") == (
        REPORT_HEADER + "\nS1003,1,12.50,12.50,0\n"
    )


def test_refund_count_ignores_status(tmp_workspace):
    input_path = tmp_workspace / "refund.csv"
    _write_csv(
        input_path,
        [
            "O1,S1,2026-11-02 10:00:00,paid,SKU-A,2,5.00",
            "O2,S1,2026-11-03 10:00:00,refunded,SKU-A,1,5.00",
        ],
    )

    paid_out = tmp_workspace / "paid.csv"
    shipped_out = tmp_workspace / "shipped.csv"

    paid_run = _run_cli(
        input_path, "2026-11-01", "2026-11-30", "paid", paid_out
    )
    shipped_run = _run_cli(
        input_path, "2026-11-01", "2026-11-30", "shipped", shipped_out
    )

    assert paid_run.returncode == 0
    assert shipped_run.returncode == 0
    assert paid_out.read_text(encoding="utf-8") == (
        REPORT_HEADER + "\nS1,1,10.00,10.00,1\n"
    )
    assert shipped_out.read_text(encoding="utf-8") == (
        REPORT_HEADER + "\nS1,0,0.00,0.00,1\n"
    )


def test_end_boundary_and_rounding(tmp_workspace):
    input_path = tmp_workspace / "boundary.csv"
    _write_csv(
        input_path,
        [
            "O1,S1,2026-11-30 23:59:59,paid,SKU-A,1,0.005",
            "O2,S2,2026-12-01 00:00:00,paid,SKU-A,1,100.00",
        ],
    )
    out_path = tmp_workspace / "boundary-report.csv"

    completed = _run_cli(
        input_path, "2026-11-01", "2026-11-30", "paid", out_path
    )

    assert completed.returncode == 0
    assert out_path.read_text(encoding="utf-8") == (
        REPORT_HEADER + "\nS1,1,0.01,0.01,0\n"
    )


def test_sort_tiebreak(tmp_workspace):
    input_path = tmp_workspace / "sort.csv"
    _write_csv(
        input_path,
        [
            "O1,S1,2026-11-02 10:00:00,paid,SKU-A,1,0.004",
            "O2,S1,2026-11-03 10:00:00,paid,SKU-A,1,0.004",
            "O3,S2,2026-11-04 10:00:00,paid,SKU-A,1,0.007",
            "O4,S3,2026-11-05 10:00:00,paid,SKU-A,1,1.00",
            "O5,S4,2026-11-06 10:00:00,paid,SKU-A,1,1.00",
        ],
    )
    out_path = tmp_workspace / "sort-report.csv"

    completed = _run_cli(
        input_path, "2026-11-01", "2026-11-30", "paid", out_path
    )

    assert completed.returncode == 0
    assert out_path.read_text(encoding="utf-8") == (
        REPORT_HEADER
        + "\nS3,1,1.00,1.00,0\n"
        + "S4,1,1.00,1.00,0\n"
        + "S1,2,0.01,0.00,0\n"
        + "S2,1,0.01,0.01,0\n"
    )


def test_shops_persist_across_status(tmp_workspace):
    input_path = PROJECT_ROOT / "data" / "orders.csv"
    paid_out = tmp_workspace / "paid-shops.csv"
    refunded_out = tmp_workspace / "refunded-shops.csv"

    paid_run = _run_cli(
        input_path, "2026-11-01", "2026-11-30", "paid", paid_out
    )
    refunded_run = _run_cli(
        input_path, "2026-11-01", "2026-11-30", "refunded", refunded_out
    )

    assert paid_run.returncode == 0
    assert refunded_run.returncode == 0
    assert "Traceback" not in paid_run.stderr
    assert "Traceback" not in refunded_run.stderr

    def read_rows(path: Path) -> list[dict[str, str]]:
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            assert reader.fieldnames == REPORT_HEADER.split(",")
            return list(reader)

    paid_rows = read_rows(paid_out)
    refunded_rows = read_rows(refunded_out)

    paid_shops = {row["shop_id"] for row in paid_rows}
    refunded_shops = {row["shop_id"] for row in refunded_rows}

    assert len(paid_shops) == 6
    assert paid_shops == refunded_shops
    assert len(refunded_rows) == 6

    for row in refunded_rows:
        assert row["gmv"] == "0.00"
        assert row["order_count"] == "0"
        assert row["avg_order_value"] == "0.00"

    assert {row["shop_id"]: int(row["refund_count"]) for row in refunded_rows} == {
        "S1001": 0,
        "S1002": 1,
        "S1003": 1,
        "S1004": 1,
        "S1005": 1,
        "S1006": 0,
    }


def test_errors_module_empty_and_abnormal_input():
    with pytest.raises(UserInputError) as empty_error:
        raise UserInputError("")
    assert str(empty_error.value) == ""

    with pytest.raises(UserInputError) as abnormal_error:
        raise UserInputError("参数错误")
    assert str(abnormal_error.value) == "参数错误"


def test_models_module_empty_and_abnormal_input():
    empty_summary = ShopSummary(
        shop_id="S0",
        order_count=0,
        gmv_raw=Decimal("0"),
        refund_count=0,
    )
    assert empty_summary.gmv_text == "0.00"
    assert empty_summary.avg_order_value_text == "0.00"
    assert format_money(Decimal("2.675")) == "2.68"

    with pytest.raises(InvalidOperation):
        format_money(Decimal("sNaN"))


def test_reader_module_empty_and_abnormal_input(tmp_workspace):
    empty_path = tmp_workspace / "module-empty.csv"
    empty_path.write_bytes(b"")
    empty_result = read_orders(empty_path)
    assert empty_result.orders == []
    assert empty_result.skipped_count == 0

    malformed_path = tmp_workspace / "module-malformed.csv"
    malformed_path.write_text("order_id,shop_id\nO1,S1\n", encoding="utf-8")
    with pytest.raises(UserInputError, match="缺少必填列"):
        read_orders(malformed_path)


def test_calculator_module_empty_and_abnormal_input():
    empty_result = calculate_summaries(
        [], date(2026, 11, 1), date(2026, 11, 30), {"paid"}
    )
    assert empty_result.summaries == []
    assert empty_result.duplicate_count == 0
    assert empty_result.duplicate_warnings == []

    out_of_range_order = OrderRecord(
        order_id="O1",
        shop_id="S1",
        order_time=datetime(2026, 12, 2, 10, 0, 0),
        status="paid",
        sku="SKU-A",
        qty=1,
        unit_price=Decimal("10.00"),
        line_no=2,
    )
    abnormal_result = calculate_summaries(
        [out_of_range_order],
        date(2026, 12, 3),
        date(2026, 12, 2),
        {"paid"},
    )
    assert abnormal_result.summaries == []


def test_writer_module_empty_and_abnormal_input(tmp_workspace):
    out_path = tmp_workspace / "module-report.csv"
    write_report(out_path, [])
    assert out_path.read_text(encoding="utf-8") == REPORT_HEADER + "\n"

    with pytest.raises(UserInputError, match="输出路径是目录"):
        write_report(tmp_workspace, [])


def test_export_module_empty_and_abnormal_input(tmp_workspace):
    empty_path = tmp_workspace / "module-cli-empty.csv"
    empty_path.write_bytes(b"")
    out_path = tmp_workspace / "module-cli-report.csv"

    completed = _run_cli(
        empty_path, "2026-11-01", "2026-11-30", "paid", out_path
    )

    assert completed.returncode == 0
    assert "INFO: 无有效订单" in completed.stderr
    assert "Traceback" not in completed.stderr
    assert out_path.read_text(encoding="utf-8") == REPORT_HEADER + "\n"

    with pytest.raises(UserInputError):
        parse_statuses("")
    with pytest.raises(UserInputError):
        parse_date("2026/13/01", "--start")
