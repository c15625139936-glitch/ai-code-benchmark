#!/usr/bin/env python3
import argparse, csv, os
from datetime import datetime

FIELDS = ["run_id","date","tool","model","first_run_passed","error_rounds",
          "manual_fix","tests_written","edge_cases","minutes","loc","tokens","notes"]

p = argparse.ArgumentParser()
p.add_argument("--tool", required=True)
p.add_argument("--model", default="")
p.add_argument("--first-pass", type=int, default=0)
p.add_argument("--error-rounds", type=int, default=0)
p.add_argument("--manual-fix", type=int, default=0)
p.add_argument("--tests", default="N")
p.add_argument("--edge", default="N")
p.add_argument("--minutes", type=float, default=0)
p.add_argument("--loc", type=int, default=0)
p.add_argument("--tokens", type=int, default=0)
p.add_argument("--notes", default="")
a = p.parse_args()

path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scorecard.csv")
rows = []
if os.path.exists(path) and os.path.getsize(path) > 0:
    with open(path, newline="", encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if (r.get("tool") or "").strip()]

row = {
    "run_id": f"R{len(rows)+1:03d}",
    "date": datetime.now().strftime("%Y-%m-%d"),
    "tool": a.tool, "model": a.model,
    "first_run_passed": a.first_pass, "error_rounds": a.error_rounds,
    "manual_fix": a.manual_fix, "tests_written": a.tests, "edge_cases": a.edge,
    "minutes": a.minutes, "loc": a.loc, "tokens": a.tokens, "notes": a.notes,
}

need_header = (not os.path.exists(path)) or os.path.getsize(path) == 0
with open(path, "a", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=FIELDS)
    if need_header:
        w.writeheader()
    w.writerow(row)

print(f"已记录 {row['run_id']} | {a.tool} | 首轮通过={a.first_pass} | 返工={a.error_rounds} 轮 | 耗时={a.minutes} 分钟")
