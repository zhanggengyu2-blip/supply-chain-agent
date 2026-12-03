---
name: procurement-analysis
description: 用本地模拟采购记录分析金额、订单状态、单品价格或分仓库存，输出带数据依据的报告。
---

# 采购分析

1. **确定范围**。明确日期、供应商、单品和仓库中与任务有关的条件。用 `supplier_page` 按供应商编码 `supplier_code` 或名称 `name` 查供应商 ID。用 `part_page` 按单品编码 `part_code` 或名称 `name` 查单品。用 `warehouse_list` 将仓名对应到 `warehouseCode`。
2. **采集数据**。全范围的单期订单金额、笔数和状态分布用 `order_statistics`。涉及供应商、订单状态或按月分组时，用 `order_page` 读取表头的 `supplierId`、`totalAmount`、`status`、`orderTime`。需要单品价格或采购数量时，用 `order_search_details` 读取 `partDetail`、`supplierDetail`、`unitPrice` 和 `quantity`。明细分析如需限制订单状态，按 `orderId` 对齐已筛选表头。库存任务用 `inventory_page` 按 `warehouse_code`、`part_code` 筛选。
3. **整理记录**。确认 `code` 表示成功。分页读取 `data.records`，按 `data.current`、`data.pages` 和 `data.total` 确定已覆盖范围。按 ID 或编码对齐对象，保留价格和数量的单位。缺失值标为缺失，范围受限时记录实际读取页数。
4. **选取指标**。订单金额按表头汇总，明细可按单品与计量单位汇总采购数量、比较历史单价。分期对比使用相同口径，并在基期金额为正时计算变化率。库存对比保留仓库和库位，分别列出实物量、安全库存和预计量。
5. **形成结论**。用 Markdown 表格给出统计值及对应记录。列明工具、时间范围、状态筛选和样本量，再据此给出结论和采购建议。判断交付准时率、质检合格率和库存周转率需要对应的签收、质检或出库记录，有数据缺口时说明缺少的依据。
