"""Agent 工具允许名单与本地模拟写入约束。"""
from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import ToolMessage

ERP_READ_TOOLS = frozenset({
    "supplier_get", "supplier_page",
    "part_query", "part_by_supplier", "part_page",
    "warehouse_list",
    "order_get", "order_page", "order_search_details", "order_statistics",
    "inventory_warning", "inventory_page", "inventory_check", "inventory_get",
})
MOCK_WRITE_TOOLS = frozenset({
    "supplier_create", "supplier_update_status", "part_create",
    "order_create", "order_update", "order_update_status",
    "inventory_inbound", "inventory_outbound",
})
LOCAL_TOOLS = frozenset({"write_todos", "task", "read_memory", "remember", "list_skills", "read_skill", "read_skill_resource",
    "ls", "read_file", "write_file", "edit_file", "glob", "grep", "compact_conversation"})
ALLOWED_TOOLS = ERP_READ_TOOLS | LOCAL_TOOLS

def select_tools(tools, *, allow_mock_writes=False):
    return [
        tool for tool in tools
        if tool.name in ALLOWED_TOOLS or (
            allow_mock_writes
            and tool.name in MOCK_WRITE_TOOLS
            and ((getattr(tool, "metadata", None) or {}).get("_meta") or {}).get("supply_chain_mock_write") is True
        )
    ]

class ReadOnlyToolPolicy(AgentMiddleware):
    """运行时的兜底限制，同时拦截模型编造或动态添加的未授权工具。"""

    def __init__(self, mock_writes=()):
        self.allowed_tools = ALLOWED_TOOLS | (MOCK_WRITE_TOOLS & frozenset(mock_writes))

    def wrap_tool_call(self, request, handler):
        if request.tool_call["name"] not in self.allowed_tools:
            return ToolMessage(content="工具被阶段一只读策略阻止；人工审批不能解除此限制。", status="error", tool_call_id=request.tool_call["id"])
        return handler(request)

    async def awrap_tool_call(self, request, handler):
        if request.tool_call["name"] not in self.allowed_tools:
            return ToolMessage(content="工具被阶段一只读策略阻止；人工审批不能解除此限制。", status="error", tool_call_id=request.tool_call["id"])
        return await handler(request)
