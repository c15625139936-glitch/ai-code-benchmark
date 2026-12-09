"""CSV 写出层。"""
import csv
from pathlib import Path

from .errors import UserInputError
from .models import ShopSummary

OUTPUT_HEADER = ["shop_id", "order_count", "gmv", "avg_order_value", "refund_count"]


def write_report(path: Path, summaries: list["ShopSummary"]) -> None:
    """写出 CSV。

    spec-v1.1 条 9：out/ 目录不存在时自动创建。
    编码 UTF-8（不带 BOM，和 reader 层读文件的 utf-8-sig 兜底不冲突）。
    空 summaries 也输出只含表头的 CSV，由调用方负责是否给 stderr 友好提示。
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
                writer.writerow([
                    summary.shop_id,
                    summary.order_count,
                    summary.gmv_text,
                    summary.avg_order_value_text,
                    summary.refund_count,
                ])
    except UserInputError:
        raise
    except OSError as exc:
        raise UserInputError(f"无法写出报告：{path}（{exc}）") from exc
