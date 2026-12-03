"""仓库主数据查询工具。"""

import json

from fastmcp import FastMCP

from ..mock_erp import MockERPClient


def register_warehouse_tools(mcp: FastMCP, erp_client: MockERPClient):
    @mcp.tool()
    async def warehouse_list(warehouse_code: str | None = None) -> str:
        """查询仓库编码、名称和所属公司。可按 warehouse_code 精确筛选。"""
        result = await erp_client.get("/api/warehouses", params={"warehouseCode": warehouse_code})
        return json.dumps(result, ensure_ascii=False, indent=2)
