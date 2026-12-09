"""CSV 写出层。"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Sequence

from .errors import UserInputError
from .models import ShopSummary

OUTPUT_HEADER = ["shop_id", "order_count", "gmv", "avg_order_value", "refund_count"]


def write_report(path: str | Path, summaries: Sequence[ShopSummary]) -> None:
    """写出汇总 CSV。

    spec-v1.1 条 1：表头逐字一致、UTF-8、含表头行；
    spec-v1.1 条 9：输出目录不存在时自动创建；空 summaries 输出仅含表头的 CSV。

    Raises:
        UserInputError: 输出路径是目录，或写文件失败。
    """
    path = Path(path)
    try:
        if path.exists() and path.is_dir():
            raise UserInputError(f"输出路径是目录：{path}")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(OUTPUT_HEADER)
            for summary in summaries:
                writer.writerow(
                    [
                        summary.shop_id,
                        summary.order_count,
                        summary.gmv_text,
                        summary.avg_order_value_text,
                        summary.refund_count,
                    ]
                )
    except UserInputError:
        raise
    except OSError as exc:
        raise UserInputError(f"无法写出报告：{path}（{exc}）") from exc
