"""命令行入口：参数校验、分层编排、stderr 输出与退出码。

错误分层遵循 spec-v1.1 条 6：
- 文件/参数级错误 → stderr 说明原因，退出码 2；
- 行级脏数据 → stderr 输出 warning 与跳过计数，退出码 0；
- 时间范围内没有任何合法订单 → 仅表头 + stderr 提示“无有效订单”，退出码 0。
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Sequence

from .calculator import calculate_summaries
from .errors import UserInputError
from .models import VALID_STATUSES
from .reader import read_orders
from .writer import write_report

DATE_FORMAT = "%Y-%m-%d"


def parse_date(value: str, flag: str) -> date:
    """严格解析 YYYY-MM-DD；格式非法抛 UserInputError（退出码 2）。"""
    text = value.strip()
    try:
        parsed = datetime.strptime(text, DATE_FORMAT)
    except ValueError as exc:
        raise UserInputError(f"{flag} 日期格式非法：{value}（应为 YYYY-MM-DD）") from exc
    if parsed.strftime(DATE_FORMAT) != text:
        raise UserInputError(f"{flag} 日期格式非法：{value}（应为 YYYY-MM-DD）")
    return parsed.date()


def parse_statuses(value: str) -> set[str]:
    """解析逗号分隔的状态白名单；含非法值或为空抛 UserInputError（退出码 2）。

    容忍首尾空白与重复值；大小写敏感，必须是小写枚举值。
    """
    items = [item.strip() for item in value.split(",")]
    if not any(items):
        raise UserInputError("--status 不能为空")
    invalid = [item for item in items if item not in VALID_STATUSES]
    if invalid:
        legal = ", ".join(sorted(VALID_STATUSES))
        raise UserInputError(
            f"--status 含非法值：{', '.join(invalid)}（合法值：{legal}）"
        )
    return set(items)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m src.export",
        description="商家订单导出与经营汇总工具",
    )
    parser.add_argument("--input", required=True, help="输入订单 CSV 路径")
    parser.add_argument("--start", required=True, help="起始日期 YYYY-MM-DD（含）")
    parser.add_argument(
        "--end", required=True, help="结束日期 YYYY-MM-DD（含当日 23:59:59）"
    )
    parser.add_argument(
        "--status",
        required=True,
        help="计入 GMV/单量/客单价的状态，逗号分隔，如 paid,shipped,completed",
    )
    parser.add_argument("--out", required=True, help="输出 CSV 路径")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """执行一次导出；返回进程退出码（0 成功，2 文件/参数级错误）。"""
    args = build_parser().parse_args(argv)

    try:
        start = parse_date(args.start, "--start")
        end = parse_date(args.end, "--end")
        if start > end:
            raise UserInputError(f"--start（{args.start}）晚于 --end（{args.end}）")
        statuses = parse_statuses(args.status)

        read_result = read_orders(args.input)
        calc_result = calculate_summaries(
            read_result.orders, start, end, statuses
        )
        write_report(Path(args.out), calc_result.summaries)
    except UserInputError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2

    for text in read_result.warnings:
        print(text, file=sys.stderr)
    for text in calc_result.duplicate_warnings:
        print(text, file=sys.stderr)
    if read_result.skipped_count or calc_result.duplicate_count:
        print(
            f"共跳过 {read_result.skipped_count} 行；"
            f"去重忽略 {calc_result.duplicate_count} 行",
            file=sys.stderr,
        )
    if not calc_result.summaries:
        print("无有效订单", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
