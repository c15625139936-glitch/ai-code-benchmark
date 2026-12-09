#!/usr/bin/env python3
"""通用验收：校验任意 run 目录下 out/report.csv 与 out/edge.csv 是否逐字正确。"""
import csv, sys, pathlib

HEADER = ["shop_id", "order_count", "gmv", "avg_order_value", "refund_count"]
NORMAL = [
    ["S1006", "5", "418.00", "83.60", "0"],
    ["S1004", "4", "415.00", "103.75", "1"],
    ["S1005", "3", "273.20", "91.07", "1"],
    ["S1003", "3", "220.00", "73.33", "1"],
    ["S1001", "3", "139.40", "46.47", "0"],
    ["S1002", "2", "109.30", "54.65", "1"],
]
EDGE = [["S1003", "1", "12.50", "12.50", "0"]]

def check(path, expected, label):
    p = pathlib.Path(path)
    if not p.exists():
        print(f"[FAIL] {label} 文件不存在：{path}")
        return False
    rows = list(csv.reader(p.open(encoding="utf-8-sig")))
    if not rows:
        print(f"[FAIL] {label} 是空文件")
        return False
    if rows[0] != HEADER:
        print(f"[FAIL] {label} 表头不符：{rows[0]}")
        return False
    body = rows[1:]
    if body == expected:
        print(f"[OK]   {label} 表头 + {len(body)} 行逐字匹配")
        return True
    print(f"[FAIL] {label} 数据行不符")
    for i, pair in enumerate(zip(body, expected)):
        got, want = pair
        if got != want:
            print(f"       第 {i+1} 行 实际={got} 期望={want}")
    if len(body) != len(expected):
        print(f"       行数 实际={len(body)} 期望={len(expected)}")
    return False

def main():
    run = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    ok = check(run / "out/report.csv", NORMAL, "正常数据集")
    ok = check(run / "out/edge.csv", EDGE, "脏数据集") and ok
    print("\n结论：", "全部通过" if ok else "存在问题")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
