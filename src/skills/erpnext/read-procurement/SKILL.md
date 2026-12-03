---
name: erpnext-read-procurement
description: 本地供应链模拟数据的采购只读查询，解释字段、分页和数据范围。
---

## 查询工具

- `supplier_page` 分页查供应商，按名称传 `name`，按供应商编码传 `supplier_code`。需要详情时，用列表返回的数字 `id` 调用 `supplier_get`。
- `part_page` 分页查单品，按名称传 `name`，按单品编码传 `part_code`。需要详情时，用单品的数字 `id` 调用 `part_query`。
- `warehouse_list` 查询仓库，返回 `data` 数组。按仓库编码传 `warehouse_code`，只知道仓名时先读取仓库列表，匹配 `name` 后取 `warehouseCode`。
- `inventory_page` 分页查库存，按单品和仓库编码分别传 `part_code`、`warehouse_code`，也可按物料名称或库位传 `part_name`、`warehouse_location`。使用 `currentQuantity` 表示实物库存，用 `projectedQuantity` 表示含计划因素的预计数量。库存预警用 `inventory_warning`。
- `order_page` 分页查采购订单表头，可按订单号、供应商、状态和日期查询。按供应商查询时，先用 `supplier_page` 确定供应商的数字 `id`，再传给 `supplier_id`。订单状态 `0` 待审核、`1` 已审核、`2` 已发货、`3` 已收货、`4` 已完成。采购明细用 `order_get` 或 `order_search_details`。

## 说明结果

- 分页工具使用 `current`（从 1 开始）和 `size`（1～100），从 `data.records` 读取本页结果。按 `data.current`、`data.pages` 和 `data.total` 判断查询覆盖范围。
- 说明数据来源为本地供应链模拟数据，注明查询条件和返回范围。用 `code` 和 `message` 区分业务失败与成功但无记录。
- 详情和写入需要数字 ID 时，先用列表取得对应的 `id`。模拟写入由主 Agent 发起，用户批准后执行。创建采购订单时，`order_data` 是包含 `orderNumber` 和 `orderDetail` 数组的 JSON 字符串。
