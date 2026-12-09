import csv, sys

HEADER = ["shop_id", "order_count", "gmv", "avg_order_value", "refund_count"]
EXPECTED = [
    ["S1006", "5", "418.00", "83.60", "0"],
    ["S1004", "4", "415.00", "103.75", "1"],
    ["S1005", "3", "273.20", "91.07", "1"],
    ["S1003", "3", "220.00", "73.33", "1"],
    ["S1001", "3", "139.40", "46.47", "0"],
    ["S1002", "2", "109.30", "54.65", "1"],
]
EDGE_EXPECTED = [["S1003", "1", "12.50", "12.50", "0"]]

def load(path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return [r for r in csv.reader(fh) if r]

ok = True

def check(name, path, expected):
    global ok
    rows = load(path)
    if rows[0] != HEADER:
        print(f"[FAIL] {name} 表头不符：{rows[0]}"); ok = False
    else:
        print(f"[OK]   {name} 表头正确")
    body = rows[1:]
    if body == expected:
        print(f"[OK]   {name} 数据行逐字匹配（{len(body)} 行）")
    else:
        print(f"[FAIL] {name} 数据行不符"); ok = False
        for i, row in enumerate(body):
            want = expected[i] if i < len(expected) else "<多出的行>"
            if row != want:
                print(f"       第 {i+1} 行 实际={row} 期望={want}")
        if len(body) != len(expected):
            print(f"       行数 实际={len(body)} 期望={len(expected)}")

check("正常数据集 out/report.csv", "out/report.csv", EXPECTED)
check("脏数据集 out/edge.csv", "out/edge.csv", EDGE_EXPECTED)
print("\n结论：", "全部通过" if ok else "存在问题，别急着往下走")
sys.exit(0 if ok else 1)
