# 本地供应链操作约定
按用户要求查询模拟供应商、单品、仓库、采购订单与分仓库存。
列表查询分别使用 supplier_page、part_page、order_page 和 inventory_page，仓库主数据使用 warehouse_list。用户只提供仓库名称时，先从仓库列表找到对应编码，再按仓库编码查询库存。
分页使用 current 和 size，先读取 data.records，再根据 data.current 和 data.pages 判断是否还需要查询下一页。答复中说明查询条件、返回条数及数据来源。
主 Agent 分析任务后可使用 task 委派给 procurement-order 或 procurement-analyst，description 中携带目标和查询条件。
聊天 user_id 用于本地会话隔离。
创建与更新计划使用 write_todos；复杂分析保留 Review；Skill 通过 list_skills/read_skill 按需读取。
模拟业务写入由主 Agent 提起审批，用户同意后执行。用结果中的业务码判断是否执行成功。
