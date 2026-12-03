"""供应链本地模拟接口的 MCP 网关。"""
from fastmcp import FastMCP
from src.mcp_server.mock_erp import MockERPClient
from src.mcp_server.server_config import MCP_HOST, MCP_PORT
from src.mcp_server.tools.inventory_tools import register_inventory_tools
from src.mcp_server.tools.order_tools import register_order_tools
from src.mcp_server.tools.parts_tools import register_parts_tools
from src.mcp_server.tools.suppliers_tools import register_supplier_tools
from src.mcp_server.tools.warehouse_tools import register_warehouse_tools

mcp = FastMCP(name="SupplyChain-Mock-MCP", instructions="查询与操作本地供应链模拟数据。", mask_error_details=True)
mock_client = MockERPClient()
write_meta = {"supply_chain_mock_write": True}
register_supplier_tools(mcp, mock_client, write_meta=write_meta)
register_parts_tools(mcp, mock_client, write_meta=write_meta)
register_order_tools(mcp, mock_client, write_meta=write_meta)
register_inventory_tools(mcp, mock_client, write_meta=write_meta)
register_warehouse_tools(mcp, mock_client)

if __name__ == "__main__":
    mcp.run(transport="sse", host=MCP_HOST, port=MCP_PORT)
