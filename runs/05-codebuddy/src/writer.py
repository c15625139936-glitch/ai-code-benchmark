import csv
from pathlib import Path

from .errors import UserInputError
from .models import ShopSummary

OUTPUT_HEADER = ["shop_id", "order_count", "gmv", "avg_order_value", "refund_count"]


def write_report(path: Path, summaries: list[ShopSummary]) -> None:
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
