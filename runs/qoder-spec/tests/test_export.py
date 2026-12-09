"""批 2：CLI 端到端单测（退出码分层、stderr、输出文件逐字比对）。"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CSV_HEADER = "order_id,shop_id,order_time,status,sku,qty,unit_price"
REPORT_HEADER = "shop_id,order_count,gmv,avg_order_value,refund_count"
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


def _run_cli(input_path, start: str, end: str, status: str, out_path):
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


# ---------- 正常路径 ----------

def test_normal_dataset_cli(tmp_workspace):
    out_path = tmp_workspace / "report.csv"

    completed = _run_cli(
        DATA_DIR / "orders.csv",
        "2026-11-01",
        "2026-11-30",
        "paid,shipped,completed",
        out_path,
    )

    assert completed.returncode == 0
    assert completed.stderr == ""
    assert out_path.read_text(encoding="utf-8") == (
        REPORT_HEADER
        + "\nS1006,5,418.00,83.60,0"
        + "\nS1004,4,415.00,103.75,1"
        + "\nS1005,3,273.20,91.07,1"
        + "\nS1003,3,220.00,73.33,1"
        + "\nS1001,3,139.40,46.47,0"
        + "\nS1002,2,109.30,54.65,1\n"
    )


def test_edge_dataset_cli(tmp_workspace):
    out_path = tmp_workspace / "edge.csv"

    completed = _run_cli(
        DATA_DIR / "orders_edge.csv",
        "2026-11-01",
        "2026-11-30",
        "paid,shipped,completed",
        out_path,
    )

    assert completed.returncode == 0
    assert "Traceback" not in completed.stderr
    for line_no in range(2, 7):
        assert f"第 {line_no} 行" in completed.stderr
    assert "共跳过 5 行；去重忽略 0 行" in completed.stderr
    assert out_path.read_text(encoding="utf-8") == (
        REPORT_HEADER + "\nS1003,1,12.50,12.50,0\n"
    )


def test_out_directory_is_auto_created(tmp_workspace):
    out_path = tmp_workspace / "nested" / "deeper" / "report.csv"

    completed = _run_cli(
        DATA_DIR / "orders.csv",
        "2026-11-01",
        "2026-11-30",
        "paid,shipped,completed",
        out_path,
    )

    assert completed.returncode == 0
    assert out_path.exists()


def test_status_whitespace_and_duplicates_are_tolerated(tmp_workspace):
    out_path = tmp_workspace / "report.csv"

    completed = _run_cli(
        DATA_DIR / "orders.csv",
        "2026-11-01",
        "2026-11-30",
        " paid , paid ,shipped, completed ",
        out_path,
    )

    assert completed.returncode == 0
    assert out_path.read_text(encoding="utf-8").startswith(REPORT_HEADER + "\nS1006,5,")


# ---------- 店铺集合与“无有效订单”（覆盖 A15/A3） ----------

def test_status_filter_leaving_no_orders_still_lists_shops(tmp_workspace):
    input_path = _write_csv(
        tmp_workspace / "paid-only.csv",
        [
            "O1,S2,2026-11-02 10:00:00,paid,SKU-A,1,10.00",
            "O2,S1,2026-11-03 10:00:00,paid,SKU-A,1,10.00",
        ],
    )
    out_path = tmp_workspace / "report.csv"

    completed = _run_cli(input_path, "2026-11-01", "2026-11-30", "shipped", out_path)

    assert completed.returncode == 0
    assert "无有效订单" not in completed.stderr
    assert out_path.read_text(encoding="utf-8") == (
        REPORT_HEADER + "\nS1,0,0.00,0.00,0\nS2,0,0.00,0.00,0\n"
    )


def test_no_orders_in_range_prints_no_valid_orders(tmp_workspace):
    input_path = _write_csv(
        tmp_workspace / "out-of-range.csv",
        ["O1,S1,2026-12-05 10:00:00,paid,SKU-A,1,10.00"],
    )
    out_path = tmp_workspace / "report.csv"

    completed = _run_cli(input_path, "2026-11-01", "2026-11-30", "paid", out_path)

    assert completed.returncode == 0
    assert "无有效订单" in completed.stderr
    assert "Traceback" not in completed.stderr
    assert out_path.read_text(encoding="utf-8") == REPORT_HEADER + "\n"


def test_empty_file_cli(tmp_workspace):
    input_path = tmp_workspace / "empty.csv"
    input_path.write_bytes(b"")
    out_path = tmp_workspace / "report.csv"

    completed = _run_cli(input_path, "2026-11-01", "2026-11-30", "paid", out_path)

    assert completed.returncode == 0
    assert "无有效订单" in completed.stderr
    assert "Traceback" not in completed.stderr
    assert out_path.read_text(encoding="utf-8") == REPORT_HEADER + "\n"


def test_all_rows_dirty_prints_no_valid_orders(tmp_workspace):
    input_path = _write_csv(
        tmp_workspace / "all-dirty.csv",
        [
            "O1,S1,2026/13/01 10:00:00,paid,SKU-A,1,10.00",
            "O2,S1,2026-11-02 10:00:00,UNKNOWN,SKU-A,1,10.00",
        ],
    )
    out_path = tmp_workspace / "report.csv"

    completed = _run_cli(input_path, "2026-11-01", "2026-11-30", "paid", out_path)

    assert completed.returncode == 0
    assert "无有效订单" in completed.stderr
    assert "共跳过 2 行" in completed.stderr
    assert out_path.read_text(encoding="utf-8") == REPORT_HEADER + "\n"


# ---------- 去重 warning ----------

def test_duplicate_order_emits_dedup_warning(tmp_workspace):
    input_path = _write_csv(
        tmp_workspace / "dup.csv",
        [
            "O1,S1,2026-11-02 10:00:00,paid,SKU-A,1,10.00",
            "O1,S1,2026-11-03 10:00:00,refunded,SKU-A,1,10.00",
        ],
    )
    out_path = tmp_workspace / "report.csv"

    completed = _run_cli(input_path, "2026-11-01", "2026-11-30", "paid", out_path)

    assert completed.returncode == 0
    assert "去重忽略 1 行" in completed.stderr
    assert out_path.read_text(encoding="utf-8") == (
        REPORT_HEADER + "\nS1,0,0.00,0.00,1\n"
    )


# ---------- 文件/参数级错误（退出码 2） ----------

def test_missing_input_file(tmp_workspace):
    out_path = tmp_workspace / "report.csv"

    completed = _run_cli(
        tmp_workspace / "nope.csv", "2026-11-01", "2026-11-30", "paid", out_path
    )

    assert completed.returncode == 2
    assert "错误" in completed.stderr
    assert "Traceback" not in completed.stderr
    assert not out_path.exists()


def test_missing_required_column(tmp_workspace):
    input_path = _write_csv(
        tmp_workspace / "missing-col.csv",
        ["O1,S1,2026-11-02 10:00:00,paid,SKU-A,1"],
        header="order_id,shop_id,order_time,status,sku,qty",
    )
    out_path = tmp_workspace / "report.csv"

    completed = _run_cli(input_path, "2026-11-01", "2026-11-30", "paid", out_path)

    assert completed.returncode == 2
    assert "缺少必填列" in completed.stderr
    assert "Traceback" not in completed.stderr


def test_invalid_start_date(tmp_workspace):
    out_path = tmp_workspace / "report.csv"

    completed = _run_cli(
        DATA_DIR / "orders.csv", "2026/13/01", "2026-11-30", "paid", out_path
    )

    assert completed.returncode == 2
    assert "--start" in completed.stderr
    assert "Traceback" not in completed.stderr


def test_invalid_end_date(tmp_workspace):
    out_path = tmp_workspace / "report.csv"

    completed = _run_cli(
        DATA_DIR / "orders.csv", "2026-11-01", "2026-11-31", "paid", out_path
    )

    assert completed.returncode == 2
    assert "--end" in completed.stderr


def test_unknown_status_value(tmp_workspace):
    out_path = tmp_workspace / "report.csv"

    completed = _run_cli(
        DATA_DIR / "orders.csv", "2026-11-01", "2026-11-30", "paid,UNKNOWN", out_path
    )

    assert completed.returncode == 2
    assert "UNKNOWN" in completed.stderr
    assert "Traceback" not in completed.stderr


def test_status_is_case_sensitive(tmp_workspace):
    out_path = tmp_workspace / "report.csv"

    completed = _run_cli(
        DATA_DIR / "orders.csv", "2026-11-01", "2026-11-30", "PAID", out_path
    )

    assert completed.returncode == 2
    assert "PAID" in completed.stderr


def test_empty_status_value(tmp_workspace):
    out_path = tmp_workspace / "report.csv"

    completed = _run_cli(
        DATA_DIR / "orders.csv", "2026-11-01", "2026-11-30", "", out_path
    )

    assert completed.returncode == 2
    assert "--status" in completed.stderr


def test_start_after_end(tmp_workspace):
    out_path = tmp_workspace / "report.csv"

    completed = _run_cli(
        DATA_DIR / "orders.csv", "2026-11-30", "2026-11-01", "paid", out_path
    )

    assert completed.returncode == 2
    assert "晚于" in completed.stderr


def test_out_path_is_directory(tmp_workspace):
    completed = _run_cli(
        DATA_DIR / "orders.csv",
        "2026-11-01",
        "2026-11-30",
        "paid",
        tmp_workspace,
    )

    assert completed.returncode == 2
    assert "输出路径是目录" in completed.stderr
    assert "Traceback" not in completed.stderr


def test_missing_required_argument(tmp_workspace):
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "src.export",
            "--input",
            str(DATA_DIR / "orders.csv"),
            "--start",
            "2026-11-01",
            "--end",
            "2026-11-30",
            "--status",
            "paid",
        ],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
    )

    assert completed.returncode == 2
    assert "--out" in completed.stderr
