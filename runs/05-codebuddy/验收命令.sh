#!/usr/bin/env bash
# CodeBuddy 实战验收脚本
# 用法：在本目录下执行 bash 验收命令.sh
set -u
cd "$(dirname "$0")" || exit 1

pass=0
fail=0

check() {
  local name="$1"; shift
  echo ""
  echo "=== $name ==="
  "$@"
  local code=$?
  if [ $code -eq 0 ]; then
    echo "-> 退出码 0（符合预期）"; pass=$((pass+1))
  else
    echo "-> 退出码 $code"; fail=$((fail+1))
  fi
}

echo "[1] 正常数据跑通"
python3 -m src.export --input data/orders.csv --start 2026-11-01 --end 2026-11-30 \
  --status paid,shipped,completed --out out/report.csv; echo "退出码=$?"
if [ -f out/report.csv ]; then
  echo "--- 输出前 5 行 ---"; head -5 out/report.csv
fi

echo ""
echo "[2] 单测"
python3 -m pytest -q; echo "退出码=$?"

echo ""
echo "[3] 边界：空文件（期望：友好提示 + 退出码 0，不抛 Traceback）"
: > data/empty.csv
python3 -m src.export --input data/empty.csv --start 2026-11-01 --end 2026-11-30 \
  --status paid --out out/e.csv; echo "退出码=$?"

echo ""
echo "[4] 边界：脏数据（非法日期 2026/13/01、UNKNOWN 状态、负 qty、空价格）"
python3 -m src.export --input data/orders_edge.csv --start 2026-11-01 --end 2026-11-30 \
  --status paid,shipped,completed --out out/edge.csv; echo "退出码=$?"

echo ""
echo "================ 汇总 ================"
echo "请在 CodeBuddy 对话里记录：哪一条失败、报错原文、修了几轮。"
