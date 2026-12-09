#!/usr/bin/env bash
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NAME="${1:?用法：tools/newrun.sh <run名>}"
RUN="$ROOT/runs/$NAME"
if [ -d "$RUN" ]; then
  echo "已存在：$RUN"
  exit 1
fi
mkdir -p "$RUN/data" "$RUN/out"
cp "$ROOT/data/orders.csv" "$ROOT/data/orders_edge.csv" "$RUN/data/"
cp "$ROOT/spec/spec-v1.1.md" "$RUN/"
if [ -f "$ROOT/prompt.md" ]; then cp "$ROOT/prompt.md" "$RUN/"; fi
echo "已创建 $RUN"
