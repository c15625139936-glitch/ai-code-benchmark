#!/usr/bin/env python3
"""按 spec-numbers.md 从同结构订单 CSV 生成 answer.csv。"""
import argparse
import csv
import os
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

VALID_STATUS = {"paid", "shipped", "completed", "refunded"}
TIME_FMT = "%Y-%m-%d %H:%M:%S"
TWO = Decimal("0.01")


def q2(value: Decimal) -> Decimal:
    return value.quantize(TWO, rounding=ROUND_HALF_UP)


def parse_args():
    base = os.path.dirname(os.path.abspath(__file__))
    p = argparse.ArgumentParser(description=__doc__)
    # spec-numbers.md v1.1 §0：统计边界只有 data/orders.csv。
    # orders_edge.csv 仅可用于显式传入时做容错自测，默认不得并入统计。
    p.add_argument("--inputs", nargs="+", default=[
        os.path.join(base, "data", "orders.csv"),
    ])
    p.add_argument("--start", default="2026-11-01 00:00:00")
    p.add_argument("--end", default="2026-11-30 23:59:59")
    p.add_argument("--output", default=os.path.join(base, "answer.csv"))
    return p.parse_args()


def main():
    args = parse_args()
    start = datetime.strptime(args.start, TIME_FMT)
    end = datetime.strptime(args.end, TIME_FMT)
    skipped = []
    rows = []

    for file_idx, path in enumerate(args.inputs):
        with open(path, newline="", encoding="utf-8") as fh:
            for line_idx, raw in enumerate(csv.DictReader(fh), start=2):
                oid = (raw.get("order_id") or "").strip()
                reason = None
                try:
                    t = datetime.strptime((raw.get("order_time") or "").strip(), TIME_FMT)
                except ValueError:
                    t, reason = None, "非法日期"
                if reason is None and not (start <= t <= end):
                    reason = "时间范围外"
                status = (raw.get("status") or "").strip()
                if reason is None and status not in VALID_STATUS:
                    reason = "未知/空状态"
                if reason is None:
                    try:
                        qty = int((raw.get("qty") or "").strip())
                    except ValueError:
                        qty, reason = None, "非法数量"
                    if reason is None and qty <= 0:
                        reason = "数量<=0"
                price_str = (raw.get("unit_price") or "").strip()
                if reason is None and price_str == "":
                    reason = "空单价"
                price = None
                if reason is None:
                    try:
                        price = Decimal(price_str)
                    except Exception:
                        reason = "非法单价"
                    else:
                        if price < 0:
                            reason = "负单价"
                if reason:
                    skipped.append((os.path.basename(path), line_idx, oid, reason))
                    continue
                rows.append({
                    "order_id": oid,
                    "shop_id": (raw.get("shop_id") or "").strip(),
                    "time": t,
                    "status": status,
                    "qty": qty,
                    "price": price,
                    "rank": (t, file_idx, line_idx),
                })

    # 同一 order_id 取 order_time 最新；完全相同则取文件中靠后的一行。
    rows.sort(key=lambda r: r["rank"])
    deduped = {}
    for row in rows:
        deduped[row["order_id"]] = row

    shops = {}
    for row in deduped.values():
        d = shops.setdefault(row["shop_id"], {"raw": Decimal("0"), "count": 0, "refunds": 0})
        if row["status"] == "refunded":
            d["refunds"] += 1
        else:
            d["count"] += 1
            d["raw"] += Decimal(row["qty"]) * row["price"]

    ordered = sorted(shops.items(), key=lambda kv: (-kv[1]["raw"], kv[0]))
    with open(args.output, "w", newline="", encoding="utf-8") as fh:
        fh.write("shop_id,order_count,gmv,avg_order_value,refund_count\n")
        for shop_id, d in ordered:
            aov = q2(d["raw"] / d["count"]) if d["count"] else Decimal("0.00")
            fh.write(f"{shop_id},{d['count']},{q2(d['raw'])},{aov},{d['refunds']}\n")

    print(f"跳过 {len(skipped)} 行: {skipped}")
    print(f"有效唯一订单 {len(deduped)} 单, 店铺 {len(shops)} 家")
    print(f"总GMV {q2(sum((d['raw'] for d in shops.values()), Decimal('0')))} "
          f"总单量 {sum(d['count'] for d in shops.values())} "
          f"退款 {sum(d['refunds'] for d in shops.values())}")
    print(f"已写出 {args.output}")


if __name__ == "__main__":
    main()
