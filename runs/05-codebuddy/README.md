# 商家订单导出与经营汇总工具

按时间范围和状态过滤订单 CSV，按 `shop_id` 汇总 GMV、单量、客单价和退款单量。

## 安装

Python 3.10+。运行时仅使用标准库；测试依赖 pytest：

```bash
pip install -r requirements-dev.txt
```

## 用法

```bash
python3 -m src.export \
  --input data/orders.csv \
  --start 2026-11-01 \
  --end 2026-11-30 \
  --status paid,shipped,completed \
  --out out/report.csv
```

测试：

```bash
python3 -m pytest -q
```

## 输出

CSV 为 UTF-8、含表头，表头严格为：

```text
shop_id,order_count,gmv,avg_order_value,refund_count
```

上述命令在样例数据上的输出：

```text
shop_id,order_count,gmv,avg_order_value,refund_count
S1006,5,418.00,83.60,0
S1004,4,415.00,103.75,1
S1005,3,273.20,91.07,1
S1003,3,220.00,73.33,1
S1001,3,139.40,46.47,0
S1002,2,109.30,54.65,1
```

排序规则：按未舍入的 Decimal GMV 降序，GMV 相同时按 `shop_id` 升序；金额仅在写出时按 ROUND_HALF_UP 保留两位小数。

## 退出码与提示

- 文件/参数级错误：退出码 `2`，stderr 输出中文 `错误：...`。
- 行级脏数据：跳过该行，stderr 输出 warning 与跳过计数，退出码 `0`。warning 行号为物理行号，表头是第 1 行，数据行从第 2 行开始。
- 时间范围内没有任何 status 合法的订单：输出仅表头 CSV，stderr 提示“无有效订单”，退出码 `0`。

## 假设

1. `--status` 允许 `paid`、`shipped`、`completed`、`refunded`；其中 `refunded` 永不进入 GMV/单量/客单价，只贡献退款单量。
2. `--status` 只约束 GMV、单量和客单价；`refund_count` 始终按时间范围内生效状态为 `refunded` 的订单统计。
3. 有效订单指时间范围内 status 合法的任意订单（含 `refunded`）；输出行覆盖这些订单涉及的所有 `shop_id`。某店铺没有 GMV 订单时输出 `0,0.00,0.00,n`。
4. 时间范围用半开区间 `start <= order_time < end + 1 day` 实现，语义为闭区间，`--end` 含当日 `23:59:59`；时间按 naive datetime 解析。
5. 同一 `order_id` 多行时保留 `order_time` 最新的有效行；同时间戳时保留文件中后出现的一行，其余行产生 duplicate warning。
6. 行级校验先于去重；被跳过的脏数据行不参与去重。
7. 金额使用 Decimal；GMV 汇总值和客单价分别 ROUND_HALF_UP 到两位小数。客单价用未舍入 GMV 合计除以单量，避免二次舍入；单量为 0 时输出 `0.00`。
8. 排序使用未舍入 GMV，仅输出时格式化为两位小数。
9. 输入 CSV 以 `utf-8-sig` 读取以兼容 BOM；输出 CSV 以无 BOM 的 UTF-8 写出。
10. `qty <= 0`、`unit_price` 为空/非数字/负数均视为行级脏数据；`unit_price = 0` 允许。
11. 不新增 `requirements.txt`；新增 `requirements-dev.txt`，内容仅为 `pytest>=7`。
