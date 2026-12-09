按 spec-numbers.md v1.1 §0，统计对象只有 data/orders.csv；orders_edge.csv 六行整体排除（不是逐行脏数据跳过），orders.csv 内无需跳过的行，去重按 order_id 取最新 order_time（同刻取靠后行）。
用 Python（build_answer.py，Decimal + ROUND_HALF_UP）按未舍入 GMV 汇总与排序后写出 answer.csv，data/ 只读未改。
换同结构新数据无需重讲口径：改脚本的 `--inputs` 与 `--start/--end` 直接重跑即可；简报数字均取自 answer.csv，未做环比等无依据分析。
