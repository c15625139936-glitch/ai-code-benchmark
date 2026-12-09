"""CLI 入口。

用法（与 05-codebuddy 保持完全一致）：
    python3 -m src.export \
        --input data/orders.csv \
        --start 2026-11-01 --end 2026-11-30 \
        --status paid,shipped,completed \
        --out out/report.csv
"""
import argparse
import logging
from datetime import date, datetime
from pathlib import Path

from .calculator import calculate_summaries
from .errors import UserInputError
from .reader import VALID_STATUSES, read_orders
from .writer import write_report

DATE_FORMAT = "%Y-%m-%d"
LOG_FORMAT = "%(levelname)s: %(message)s"
LOGGER = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="商家订单导出与经营汇总工具")
    parser.add_argument("--input", required=True, help="输入 CSV 路径")
    parser.add_argument("--start", required=True, help="开始日期，格式 YYYY-MM-DD")
    parser.add_argument("--end", required=True, help="结束日期，格式 YYYY-MM-DD")
    parser.add_argument("--status", required=True, help="状态白名单，逗号分隔")
    parser.add_argument("--out", required=True, help="输出 CSV 路径")
    return parser


def parse_date(value: str, option: str) -> date:
    try:
        parsed = datetime.strptime(value, DATE_FORMAT).date()
    except ValueError as exc:
        raise UserInputError(
            f"{option} 日期格式非法：{value}，应为 YYYY-MM-DD"
        ) from exc
    # strptime 会把 2026-02-30 吞成 3 月 2 号，回填检查挡住
    if parsed.strftime(DATE_FORMAT) != value:
        raise UserInputError(
            f"{option} 日期格式非法：{value}，应为 YYYY-MM-DD"
        )
    return parsed


def parse_statuses(value: str) -> set[str]:
    tokens = [token.strip() for token in value.split(",")]
    if not tokens or any(not token for token in tokens):
        raise UserInputError("--status 不能为空，且不能包含空状态")
    invalid = [token for token in tokens if token not in VALID_STATUSES]
    if invalid:
        raise UserInputError(f"--status 含非法值：{', '.join(invalid)}")
    return set(tokens)


def run(args: argparse.Namespace) -> int:
    start = parse_date(args.start, "--start")
    end = parse_date(args.end, "--end")
    if start > end:
        raise UserInputError("--start 不能晚于 --end")

    statuses = parse_statuses(args.status)

    read_result = read_orders(Path(args.input))
    calculation = calculate_summaries(read_result.orders, start, end, statuses)
    write_report(Path(args.out), calculation.summaries)

    # 合并输出所有 warning
    for warning in [*read_result.warnings, *calculation.duplicate_warnings]:
        LOGGER.info(warning)

    total_skipped = read_result.skipped_count + calculation.duplicate_count
    if total_skipped:
        LOGGER.info(
            "warning: 共跳过 %d 行，忽略重复订单 %d 行",
            total_skipped,
            calculation.duplicate_count,
        )

    if not calculation.summaries:
        LOGGER.info("无有效订单")

    return 0


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format=LOG_FORMAT, force=True)
    try:
        args = build_parser().parse_args(argv)
        return run(args)
    except UserInputError as exc:
        LOGGER.info("错误：%s", exc)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
