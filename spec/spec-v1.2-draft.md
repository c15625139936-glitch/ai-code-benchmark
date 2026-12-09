# 补充规格 v1.1（对全场工具生效，贴在 prompt.md 之后）

1. 输出表头严格为：shop_id,order_count,gmv,avg_order_value,refund_count；UTF-8 编码，含表头行。
2. 单量按 order_id 去重计数；同一 order_id 多行时以 order_time 最新那行的状态为准，其余忽略并计数 warning。
3. --status 只约束 GMV、单量、客单价三项；refund_count 始终按时间范围内的 refunded 统计，不受 --status 影响。
4. 时间范围是闭区间，--end 含当日 23:59:59；order_time 按无时区 naive datetime 解析。
5. 金额用 Decimal 计算；GMV 汇总后 ROUND_HALF_UP 到 2 位，客单价 = GMV/单量 再四舍五入 2 位；单量为 0 时客单价输出 0.00。
6. 错误分层：
   - 文件/参数级错误（必填列缺失、文件不存在、--start/--end 格式非法、--status 含非法值）：直接失败，退出码 2，stderr 说明原因。
   - 行级脏数据（非法日期、未知状态、qty<=0、unit_price 空或非数字）：跳过该行，stderr 输出 warning 与跳过计数，退出码 0。
7. 空文件：输出仅含表头的 CSV，stderr 提示"无有效订单"，退出码 0。
8. 排序：GMV 降序，GMV 相同时按 shop_id 升序。
9. 读取 CSV 用 utf-8-sig 兜底 BOM；out/ 目录不存在时自动创建。
v1.1 冻结用于本轮横评；v1.2 从 Trae 第22条歧义补 order_id 粒度声明与 refund_count/去重 关系
