"""手动验收当前 MCP 服务。运行 python -m src.test.test_mcp。"""

import asyncio
import json

from fastmcp import Client
from fastmcp.client.transports import SSETransport

from src.agent.config import MCP_SSE_URL
from src.agent.tool_policy import ERP_READ_TOOLS, MOCK_WRITE_TOOLS
from src.agent.tools.mcp_client import direct_mcp_http_client


async def verify_mcp_connection():
    transport = SSETransport(MCP_SSE_URL, httpx_client_factory=direct_mcp_http_client)
    async with Client(transport, timeout=10) as client:
        tools = await client.list_tools()
        names = {tool.name for tool in tools}
        writes = {tool.name for tool in tools if (tool.meta or {}).get("supply_chain_mock_write")}
        if names != ERP_READ_TOOLS | MOCK_WRITE_TOOLS or writes != MOCK_WRITE_TOOLS:
            raise RuntimeError("运行中的 MCP 服务工具清单与当前允许名单不一致")

        queries = [
            ("supplier_page", {"name": "华东"}),
            ("part_page", {"name": "火花塞"}),
            ("warehouse_list", {"warehouse_code": "SH"}),
            ("inventory_page", {"part_code": "PART-301", "warehouse_code": "SH"}),
            ("order_page", {"supplier_id": 201}),
        ]
        for name, args in queries:
            result = await client.call_tool(name, args)
            payload = json.loads(result.content[0].text)
            rows = payload["data"] if name == "warehouse_list" else payload["data"]["records"]
            if payload["code"] != 200 or not rows:
                raise RuntimeError(f"{name} 未返回预期的模拟查询结果")
            print(f"{name} 通过")

    print(f"MCP 提供 {len(names)} 个工具，含 {len(writes)} 个模拟写入工具。")


if __name__ == "__main__":
    asyncio.run(verify_mcp_connection())
