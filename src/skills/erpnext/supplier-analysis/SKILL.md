---
name: supplier-analysis
description: 按供应商比较合作状态、信用评级、采购订单和同单品历史采购价，说明比较依据与数据缺口。
---

# 供应商分析

## 查询资料

- 用 `supplier_page` 从 `supplier_code` 或名称 `name` 找到供应商，读取数字 `id`、`supplierCode`、`name`、`status` 和 `creditRating`。状态 `1` 为合作中，`0` 为已停止。比较评级时保留未评级记录并单列数量。
- 用 `part_by_supplier` 按 `supplier_id` 查供应商关联单品，在 `data` 数组中读取编码、名称、单位和主数据采购价 `purchasePrice`。只有单品规格或型号会影响可比性时，再用 `part_query` 核对详情。
- 用 `order_page` 按供应商的 `supplier_id` 和相同日期范围查订单。从 `data.records` 读取订单号、状态和金额，并核对 `data.pages` 是否已覆盖。需要同一单品的历史采购价格时，用 `order_search_details` 按单品名称和日期查明细，再用 `partDetail.partCode` 和 `supplierDetail.id` 筛出匹配记录，读取 `unitPrice`、`quantity` 与 `orderTime`。

## 对比与结论

- 只有单品、规格和计量单位一致的明细才可比较价格。报告价格类型、时间区间和样本量。数量合计大于零时，可用各明细的 `unitPrice × quantity` 之和除以数量之和计算加权均价。主数据采购价与历史订单明细价格分别列示。
- 用 Markdown 表格展示供应商、状态、信用评级、订单数和采购金额。涉及价格时另列单品、单位和可比明细。若要求综合评分，先确认评分维度和权重，并说明缺失数据的处理方式。
- 注明来源为本地供应链模拟数据，并写清时间和订单状态口径。供货覆盖可基于关联单品和订单记录描述。交付准时率、交货周期和品质表现需要计划、签收与质检数据。
