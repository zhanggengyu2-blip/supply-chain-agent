---
name: inventory-optimizer
description: 按单品和仓库核对安全库存预警、差额和在途量，给出补货核查顺序。
---

# 库存优化

## 获取数据

- 全局预警用 `inventory_warning`，直接读取 `data` 数组。预警条件是该库存记录的实物量 `currentQuantity` 低于安全库存 `safetyStock`。
- 单品或分仓核对用 `inventory_page`，传 `part_code`、`warehouse_code` 或库位 `warehouse_location`，逐页读取 `data.records`。只有仓名时，先用 `warehouse_list` 找到 `warehouseCode`。
- 用 `inventory_check` 获取全局 SKU 数、预警记录数和实物库存估值。回答局部问题时，从该范围的库存明细独立计算汇总。

## 分析与建议

1. 以单品和库位为单位列出实物量 `currentQuantity`、安全库存 `safetyStock`、已预留 `reservedQuantity`、在途采购 `orderedQuantity` 和预计库存 `projectedQuantity`。单位取 `partDetail.unit`。
2. 计算安全库存差额 `max(0, safetyStock - currentQuantity)`。优先核查有差额且在途量为零的记录，有在途量时结合预计库存核对可能缓解的缺口。计划时同时核对到货时间与需求。
3. 用户要求按库存金额排序时，用范围内各记录的实物量乘以 `partDetail.purchasePrice` 估值，按单品汇总。总价值大于零时可展示价值占比，已有业务分档阈值时按阈值分档。
4. 用 Markdown 表格给出单品、仓库、库位、库存和差额，并注明数据范围与筛选。安全库存重新定标和再订购点需要历史消耗和补货周期；判定呆滞料需要历史出入库记录。数据不足时给出需要补充的字段，以及可以先核对的现有预警。

## 有补充历史时

- 用户提供每日实际消耗、固定交货期和目标不缺货概率时，可以估算安全库存和再订购点。若每日需求波动相互独立且稳定，交期内总需求可用正态分布近似，交期为 `L` 天时，安全库存估算为 `max(0, z × 日消耗标准差 × √L)`，再订购点为 `平均日消耗 × L + 安全库存`。`z` 取自约定不缺货概率的正态分位数，结果按业务计量单位向上取整并注明假设。交期不稳定或需求有季节性时，优先根据历史实际交期内的消耗分布估算。
- 用户提供年度实际消耗和统一口径的单位成本时，可以计算各单品年度消耗金额，降序排列并算累计占比，再按约定阈值划分 ABC 等级。呆滞料使用最近出库日期和用户指定的无消耗期限判断。
