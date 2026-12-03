"""阶段一只注册读取工具，旧 Java ERP 工具保持未注册。"""
from ..erpnext.models import ERPNextSettings, Query, BinQuery, PurchaseOrderQuery, Supplier, Item, Warehouse, Bin, PurchaseOrder, ReadResult
from fastmcp.exceptions import ToolError
from ..erpnext.client import ERPNextClient, ERPNextError
from ..erpnext.adapter import ERPNextAdapter

async def read(doctype, query):
    try:
        async with ERPNextClient(ERPNextSettings.from_env()) as client:
            return await ERPNextAdapter(client).query(doctype, query)
    except ERPNextError as exc:
        # MCP 边界只对外暴露脱敏后的错误代码和状态。
        raise ToolError(str(exc)) from None

def register_erpnext_tools(mcp, read_source=read):
    @mcp.tool()
    async def erpnext_suppliers(query: Query) -> ReadResult[Supplier]:
        """查询供应商列表，或按供应商编码精确查询。"""
        return await read_source("Supplier", query)

    @mcp.tool()
    async def erpnext_items(query: Query) -> ReadResult[Item]:
        """查询单品，item_code 为字符串业务编码。"""
        return await read_source("Item", query)

    @mcp.tool()
    async def erpnext_warehouses(query: Query) -> ReadResult[Warehouse]:
        """查询仓库，返回仓库编码、名称与公司。"""
        return await read_source("Warehouse", query)

    @mcp.tool()
    async def erpnext_bins(query: BinQuery) -> ReadResult[Bin]:
        """查询分仓库存，可按单品编码和仓库筛选。"""
        return await read_source("Bin", query)

    @mcp.tool()
    async def erpnext_purchase_orders(query: PurchaseOrderQuery) -> ReadResult[PurchaseOrder]:
        """查询采购订单表头，可按单号、供应商、业务状态和单据状态筛选。"""
        return await read_source("Purchase Order", query)
