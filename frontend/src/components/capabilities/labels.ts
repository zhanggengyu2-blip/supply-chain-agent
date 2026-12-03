const TOOL_LABELS = new Map([
  ["supplier_page", "分页查询供应商"],
  ["supplier_get", "查询供应商详情"],
  ["supplier_create", "创建供应商"],
  ["supplier_update_status", "更新供应商合作状态"],
  ["part_page", "分页查询零部件"],
  ["part_query", "查询零部件详情"],
  ["part_by_supplier", "按供应商查询零部件"],
  ["part_create", "创建零部件"],
  ["warehouse_list", "查询仓库"],
  ["inventory_page", "查询分仓库存"],
  ["inventory_warning", "查询库存预警"],
  ["inventory_check", "查询库存盘点汇总"],
  ["inventory_get", "查询库存详情"],
  ["inventory_inbound", "库存入库"],
  ["inventory_outbound", "库存出库"],
  ["order_page", "分页查询采购订单"],
  ["order_get", "查询采购订单详情"],
  ["order_search_details", "搜索采购订单明细"],
  ["order_statistics", "查询采购统计"],
  ["order_create", "创建采购订单"],
  ["order_update", "更新采购订单"],
  ["order_update_status", "更新采购订单状态"],
]);

const SUBAGENT_LABELS = new Map([
  ["procurement-analyst", "采购分析专家"],
  ["procurement-order", "采购查询专家"],
  ["general-purpose", "通用辅助"],
]);

const SKILL_LABELS = new Map([
  ["erpnext-read-procurement", "采购只读查询"],
  ["procurement-analysis", "采购综合分析"],
  ["supplier-analysis", "供应商分析"],
  ["inventory-optimizer", "库存优化"],
  ["price-comparison", "采购报价对比"],
  ["report-generator", "采购报告"],
  ["supplier-price-urls", "供应商报价链接"],
  ["web-scraper", "网页信息提取"],
  ["web-content-fetcher", "网页内容转 Markdown"],
]);

export function capabilityLabel(view: "skills" | "tools" | "subagents", name: string) {
  if (view === "tools") return TOOL_LABELS.get(name) ?? name;
  if (view === "subagents") return SUBAGENT_LABELS.get(name) ?? name;
  return SKILL_LABELS.get(name) ?? name;
}
