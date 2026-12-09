计算方法：用 Python 按 spec-numbers.md 逐行校验、按 order_id 去重（同时间取靠后行），以 Decimal 原始精度累加后 ROUND_HALF_UP 保留两位，代码内联执行、未额外落盘。
换同结构新数据：只需替换输入文件与时间范围即可重跑同一逻辑，口径无需重新讲一遍；若要完全自动化，需把这段逻辑固化成脚本。
本次假设：第一轮仅统计 data/orders.csv，data/orders_edge.csv 作为脏数据样例未并入（已在 brief.md 说明）。
