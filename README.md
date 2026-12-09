# AI Code 工具横评

同一任务、同一数据集、同一口径，横评 AI 编程工具的工作模式。

- 唯一口径：spec/spec-v1.1.md
- 数据集：data/orders.csv、data/orders_edge.csv
- 评分主表：scorecard.csv
- 报告正文：report.md

## 复现

    tools/newrun.sh <run名>
    python3 tools/verify.py runs/<run名>

## 指标

首轮通过率、返工轮次、人工介入次数、测试与边界覆盖、耗时、代码行数。
