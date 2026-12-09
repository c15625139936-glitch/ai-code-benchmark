# 商家订单导出与经营汇总工具（qoder-spec）

按 `spec/spec-v1.1.md` 实现的口径实现版本。输入订单明细 CSV，按时间范围与状态白名单汇总每家店铺的
单量、GMV、客单价与退款单量，输出 CSV。

- 唯一口径：`spec/spec-v1.1.md`（9 条）+ 本次 3 条人工覆盖，见下文「裁定记录」。
- `spec/spec-v1.2-draft.md` **不是**口径来源，仅为待办记录，未参与实现。
- `prompt.md` 为基础任务书；与 spec 冲突时以 spec 为准（例如 `prompt.md:19` 的逐行舍入被 `spec:7` 的汇总后舍入取代）。

## 目录结构

```
runs/qoder-spec/
├── data/                 # 输入数据集（orders.csv、orders_edge.csv）
├── out/                  # 输出目录（report.csv、edge.csv）
├── src/
│   ├── __init__.py
│   ├── errors.py         # UserInputError：文件/参数级错误
│   ├── models.py         # 常量与数据模型、金额格式化
│   ├── reader.py         # 读取解析 + 行级脏数据跳过
│   ├── calculator.py     # 时间过滤 → 去重 → 店铺聚合 → 排序
│   ├── writer.py         # CSV 写出
│   └── export.py         # CLI 入口
├── tests/
│   ├── test_reader.py
│   ├── test_calculator.py
│   └── test_export.py
├── requirements-dev.txt  # 仅测试依赖
└── README.md
```

## 安装

Python 3.10+，**仅使用标准库**，无运行时依赖（未使用 pandas / openpyxl）。

```bash
cd runs/qoder-spec
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
```

## 用法

```bash
.venv/bin/python -m src.export \
  --input data/orders.csv \
  --start 2026-11-01 \
  --end 2026-11-30 \
  --status paid,shipped,completed \
  --out out/report.csv
```

| 参数 | 说明 |
|---|---|
| `--input` | 输入订单 CSV，字段 `order_id,shop_id,order_time,status,sku,qty,unit_price` |
| `--start` | 起始日期 `YYYY-MM-DD`，含当日 00:00:00 |
| `--end` | 结束日期 `YYYY-MM-DD`，含当日 23:59:59 |
| `--status` | 计入 GMV／单量／客单价的状态，逗号分隔；`refund_count` 不受此参数影响 |
| `--out` | 输出 CSV 路径，父目录不存在时自动创建 |

### 退出码与错误分层

| 场景 | 退出码 | stderr |
|---|---|---|
| 正常导出 | 0 | 无 warning 时为空 |
| 行级脏数据（非法日期、未知状态、qty<=0、unit_price 空/非数字等） | 0 | 逐行 warning + 跳过计数 |
| 时间范围内没有任何合法订单（含空文件、仅表头、全脏行） | 0 | `无有效订单`，输出仅含表头 |
| 输入文件不存在、必填列缺失、非 UTF-8、CSV 解析失败 | 2 | `错误：<原因>` |
| `--start` / `--end` 格式非法、`--start` 晚于 `--end`、`--status` 含非法值或为空 | 2 | `错误：<原因>` |
| 输出路径是目录或写文件失败 | 2 | `错误：<原因>` |

任何情况下都不向用户抛 Traceback。

## 示例输出

### 正常数据集 `data/orders.csv`

```csv
shop_id,order_count,gmv,avg_order_value,refund_count
S1006,5,418.00,83.60,0
S1004,4,415.00,103.75,1
S1005,3,273.20,91.07,1
S1003,3,220.00,73.33,1
S1001,3,139.40,46.47,0
S1002,2,109.30,54.65,1
```

stderr 为空（无脏数据、无重复订单）。

### 脏数据集 `data/orders_edge.csv`

```csv
shop_id,order_count,gmv,avg_order_value,refund_count
S1003,1,12.50,12.50,0
```

stderr：

```
warning: 第 2 行跳过：order_time 格式非法
warning: 第 3 行跳过：status 非法：UNKNOWN
warning: 第 4 行跳过：qty 必须大于 0
warning: 第 5 行跳过：unit_price 为空
warning: 第 6 行跳过：status 非法：空
共跳过 5 行；去重忽略 0 行
```

## 测试

```bash
.venv/bin/python -m pytest -q
```

覆盖：读取解析（正常/空文件/仅表头/缺列/非 UTF-8/BOM/15 种行级脏数据）、汇总计算（去重、时间闭区间、
店铺集合、refund_count 作用域、舍入与排序）、CLI 端到端（退出码矩阵、stderr、输出逐字比对）。

## 验收

```bash
cd runs/qoder-spec
.venv/bin/python -m src.export --input data/orders.csv --start 2026-11-01 --end 2026-11-30 \
  --status paid,shipped,completed --out out/report.csv
.venv/bin/python -m src.export --input data/orders_edge.csv --start 2026-11-01 --end 2026-11-30 \
  --status paid,shipped,completed --out out/edge.csv

cd ../..
python3 tools/verify.py runs/qoder-spec
```

---

# 裁定记录

本节分三类**独立**记录，**不混写**：

1. `spec/spec-v1.1.md` 明文规定 —— 无需裁决，直接实现；
2. 用户裁决 —— 用户在方案确认阶段明确「确认采用」或「人工覆盖」；
3. 方案默认值 —— 由实现方提出，**现已全部获用户确认**，无遗留未确认项。

A1–A18 的编号沿用第一阶段方案中的歧义清单编号。

## 一、spec-v1.1.md 明文规定

| spec 条 | 行号 | 明文内容 | 固定了哪些歧义 |
|---|---|---|---|
| 条 1 | spec-v1.1.md:3 | 表头严格为 `shop_id,order_count,gmv,avg_order_value,refund_count`；UTF-8；含表头行 | 输出字段与编码 |
| 条 2 | spec-v1.1.md:4 | 单量按 `order_id` 去重；多行时以 `order_time` 最新那行的状态为准，其余忽略并计数 warning | A1 的「去重粒度」与「最新行决定状态」部分 |
| 条 3 | spec-v1.1.md:5 | `--status` 只约束 GMV／单量／客单价；`refund_count` 始终按时间范围内的 refunded 统计 | A4 的「refund_count 不受 --status 影响」部分、A5/A6 的作用域部分 |
| 条 4 | spec-v1.1.md:6 | 时间范围闭区间，`--end` 含当日 23:59:59；`order_time` 按无时区 naive datetime 解析 | 时间边界为闭区间、naive 解析 |
| 条 5 | spec-v1.1.md:7 | 金额用 Decimal；GMV 汇总后 ROUND_HALF_UP 到 2 位；客单价 = GMV/单量 再舍入 2 位；单量为 0 输出 0.00 | A8 的「汇总后舍入」「Decimal」「单量 0 → 0.00」部分 |
| 条 6 | spec-v1.1.md:9-10 | 文件/参数级错误退出码 2；行级脏数据跳过 + warning + 跳过计数，退出码 0 | 错误分层、退出码 0/2 |
| 条 7 | spec-v1.1.md:11 | 空文件：仅表头 + stderr「无有效订单」+ 退出码 0 | 空文件行为 |
| 条 8 | spec-v1.1.md:12 | 排序：GMV 降序，GMV 相同时按 `shop_id` 升序 | 排序方向与 tie-break 字段 |
| 条 9 | spec-v1.1.md:13 | 读取用 `utf-8-sig` 兜底 BOM；`out/` 不存在时自动创建 | BOM 兜底、输出目录 |

## 二、用户裁决

### 2.1 人工覆盖（用户明确推翻方案默认值，共 3 条）

| 编号 | 歧义 | 用户裁决 | 与方案默认值的差异 |
|---|---|---|---|
| A8 | 舍入链与排序基准 | 排序按**未舍入的 Decimal GMV** 降序，平局按 `shop_id` 字符串升序；GMV 与客单价仍按汇总后 ROUND_HALF_UP 两位；**客单价用未舍入 GMV / 单量再舍入**，避免二次舍入 | 方案默认是「按已舍入 GMV 排序、客单价用已舍入 GMV 除」；已改为 `(-gmv_raw, shop_id)` 与 `gmv_raw / order_count` |
| A15 | 「空文件／无有效订单」触发条件，与 A3 冲突 | 店铺集合只由「时间范围内的合法订单」决定，与 `--status` 无关；`--status` 过滤后无剩余订单时**仍输出**这些店铺的 `0,0.00,0.00,N` 行；**只有时间范围内完全没有合法订单时**才输出仅表头 + `无有效订单` + 退出码 0 | 方案默认是「无有效订单」在「无任何订单进入汇总」时触发；已收窄为「时间范围内无合法订单」 |
| A18(a) | 同一 `order_id` 出现在不同 `shop_id` 下 | 取 `order_time` 最新行，并采用**该行的 `shop_id`** | 方案未给出归属规则；实现为去重后以最新行的 `shop_id` 聚合 |

### 2.2 用户确认采用方案默认值

| 编号 | 歧义 | 处置（用户已确认） |
|---|---|---|
| A1 | 去重与脏行过滤的先后、相同 `order_time` 的 tie-break | 先在读取层剔除脏行，再去重；`order_time` 相同时取文件中**后出现**的一行 |
| A2 | 空 `status` / 空 `order_id` / 空 `shop_id` 的归类 | 一律视为行级脏数据，跳过并记 warning |
| A3 | 店铺集合是否受 `--status` 影响、`order_count=0` 是否输出 | 输出 `order_count=0` 的店铺行（其最终触发条件以 2.1 的 A15 覆盖为准） |
| A4 | `--status` 含 `refunded` 时是否计入 GMV | 不计入；GMV 状态集合 = `--status` ∩ {paid, shipped, completed}，`refunded` 永不进 GMV |
| A5 | `refund_count` 是否按 `order_id` 去重 | 按订单级（去重后）计数，同一 `order_id` 多行 refunded 只计 1 |
| A6 | `refund_count` 用去重后状态还是原始行 | 用去重后的订单状态 |
| A9 | `qty` 是否必须为正整数 | 必须能解析为整数且 > 0，否则行级脏数据（`2.5`、空值都跳过） |
| A10 | 负 `unit_price` 是否算脏 | 算行级脏数据；非有限值（NaN/Infinity）同样跳过 |
| A11 | `--status` 取值规范化 | 去首尾空白、大小写敏感（必须小写枚举）、容忍重复值、空值 → 退出码 2 |
| A12 | `--start` / `--end` 格式与 `start > end` | 仅接受 `YYYY-MM-DD`；其他格式 → 退出码 2；`start > end` → 退出码 2 |
| A13 | 时间上界精度 | `<= end 当日 23:59:59.999999`（`datetime.time.max`），整天计入 |
| A14 | `order_time` 可接受格式 | 严格 `%Y-%m-%d %H:%M:%S` 并做回填校验，`2026-02-30`、非补零写法一律判非法 |
| A16 | 输出编码细节与换行 | UTF-8 不带 BOM，行结束符 `\n` |
| A17 | warning 文案与跳过计数格式 | 每行一条 `warning: 第 N 行…`，末尾一行 `共跳过 X 行；去重忽略 Y 行`（两者皆为 0 时不输出该汇总行） |
| A18(b) | `shop_id` 升序规则 | 字符串（字典序）升序 |
| A18(c) | 必填列匹配容忍度 | 表头名去首尾空白、精确大小写匹配、多余列忽略；缺列 → 退出码 2 |
| A18(d) | 未预期异常的退出码 | I/O 类失败（写文件失败、路径是目录）统一映射为退出码 2 并说明原因 |

## 三、方案默认值（用户已确认）

以下条目非 spec 明文，最初由实现方自行假定；用户已确认整节按现状保留，其中 A7 明确「保持现状、不修改、不补测试」。
「风险／影响」一列予以保留，用于说明日后若口径变化时的改动面。

| 编号 | 事项 | 当前默认 | 风险／影响 |
|---|---|---|---|
| **A7** | **时间过滤与去重的先后顺序** | 先按时间范围过滤，再在范围内按 `order_id` 去重（用户确认保持现状，不修改、不补测试） | 若某订单最新行在范围外、较早行在范围内：当前实现会保留范围内的那一行；若改为「先全局去重再过滤」，该订单将整单消失。两个数据集均未触发 |
| 新增 | `sku` 为空是否算脏数据 | **不算**；`sku` 是必填列（缺列报错），但其值不参与任何汇总，空值不跳过 | 若业务要求 `sku` 必填，需补一条行级校验 |
| 新增 | 行字段数少于表头（短行） | 判为行级脏数据（`字段数不足`），跳过并记 warning | spec 条 6 的脏数据清单未列此项 |
| 新增 | 表头出现重复列名 | 按 `csv.DictReader` 行为，取最后一次出现的列 | 极罕见；若需报错需显式加校验 |
| 新增 | 输出文件已存在 | 直接覆盖，不做备份、不报错 | 无 |
| 新增 | 成功且无 warning 时的输出 | stdout 与 stderr 均为空，不打印「完成」提示 | 若需要进度提示需另加 |
| 新增 | 缺少必填 CLI 参数 | 由 `argparse` 以退出码 2 结束并打印用法 | spec 条 6 的参数级错误清单未列「参数缺失」 |

## 已知边界行为（由上述裁定推导，非新增假设）

- 时间范围内有合法订单、但全部被 `--status` 过滤掉：输出各店铺的 `0,0.00,0.00,N` 行，**不**打印「无有效订单」。
- 时间范围内没有合法订单（空文件、仅表头、全脏行、全部超出时间范围）：输出仅表头 + 「无有效订单」+ 退出码 0。
- `refund_count` 为 0 的店铺行仍会输出（店铺集合由时间范围内的合法订单决定）。
