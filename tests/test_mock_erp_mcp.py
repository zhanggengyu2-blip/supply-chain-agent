import json

import httpx
import pytest
from fastmcp import Client

from src.agent.tool_policy import ERP_READ_TOOLS, MOCK_WRITE_TOOLS
from src.mcp_server import mock_erp
from src.mcp_server.server_main import mcp
from src.mock_erp import app as mock_api

pytestmark = pytest.mark.mock_erp


@pytest.fixture
def requests_to_mock(monkeypatch):
    requests = []
    original = httpx.AsyncClient
    monkeypatch.setattr(mock_api, "STATE", mock_api.SEED.model_copy(deep=True))
    monkeypatch.setattr(mock_erp, "MOCK_ERP_BASE_URL", "http://127.0.0.1:9100")

    async def record(request):
        requests.append(request)

    def connect(**kwargs):
        return original(
            **kwargs,
            transport=httpx.ASGITransport(app=mock_api.app),
            event_hooks={"request": [record]},
        )

    monkeypatch.setattr(mock_erp.httpx, "AsyncClient", connect)
    return requests


async def test_default_server_registers_only_the_22_mock_tools():
    async with Client(mcp) as client:
        tools = await client.list_tools()
    assert len(tools) == 22
    assert {tool.name for tool in tools} == ERP_READ_TOOLS | MOCK_WRITE_TOOLS
    assert {
        tool.name for tool in tools if (tool.meta or {}).get("supply_chain_mock_write")
    } == MOCK_WRITE_TOOLS


@pytest.mark.parametrize(
    ("tool", "args", "path", "key", "value"),
    [
        ("supplier_page", {"name": "华东"}, "/api/suppliers/page", "supplierCode", "SUP-201"),
        ("supplier_page", {"supplier_code": "SUP-201"}, "/api/suppliers/page", "supplierCode", "SUP-201"),
        ("part_page", {"name": "火花塞"}, "/api/parts/page", "partCode", "PART-301"),
        ("part_page", {"part_code": "PART-301"}, "/api/parts/page", "partCode", "PART-301"),
        ("warehouse_list", {"warehouse_code": "SH"}, "/api/warehouses", "warehouseCode", "SH"),
        ("inventory_page", {"part_code": "PART-301", "warehouse_code": "SH"},
         "/api/inventory/page", "currentQuantity", 12),
        ("order_page", {"supplier_id": 201, "status": 0},
         "/api/orders/page", "orderNumber", "PO20261120001"),
    ],
)
async def test_read_tools_preserve_search_and_filters(requests_to_mock, tool, args, path, key, value):
    async with Client(mcp) as client:
        result = await client.call_tool(tool, args)
    assert not result.is_error
    data = json.loads(result.content[0].text)["data"]
    rows = data if tool == "warehouse_list" else data["records"]
    assert [row[key] for row in rows] == [value]
    assert requests_to_mock[-1].url.path == path
    assert all(
        request.method == "GET" and "Authorization" not in request.headers
        for request in requests_to_mock
    )


async def test_pagination_outside_window_and_mismatched_warehouse(requests_to_mock):
    async with Client(mcp) as client:
        first = await client.call_tool("supplier_page", {"size": 1})
        second = await client.call_tool("supplier_page", {"current": 2, "size": 1})
        empty = await client.call_tool("inventory_page", {"warehouse_code": "GZ", "part_code": "PART-301"})
    first_page = json.loads(first.content[0].text)["data"]
    second_page = json.loads(second.content[0].text)["data"]
    assert first_page["current"] < first_page["pages"]
    assert second_page["records"][0]["supplierCode"] == "SUP-202"
    assert second_page["current"] == second_page["pages"]
    assert json.loads(empty.content[0].text)["data"]["records"] == []


async def test_mock_connection_failure_is_a_tool_error(monkeypatch):
    original = httpx.AsyncClient

    def unavailable(request):
        raise httpx.ConnectError("internal connection details", request=request)

    monkeypatch.setattr(
        mock_erp.httpx, "AsyncClient",
        lambda **kwargs: original(**kwargs, transport=httpx.MockTransport(unavailable)),
    )
    async with Client(mcp) as client:
        result = await client.call_tool("supplier_page", {}, raise_on_error=False)
    assert result.is_error
    assert "模拟接口连接失败" in result.content[0].text
    assert "internal connection details" not in result.content[0].text


ORDER_DATA = json.dumps({
    "orderNumber": "PO-MCP-001",
    "orderDetail": [{"partId": 301, "quantity": 2, "unitPrice": 25.5}],
})


@pytest.mark.parametrize(
    ("tool", "args", "method", "path"),
    [
        ("supplier_page", {}, "GET", "/api/suppliers/page"),
        ("supplier_get", {"id": 201}, "GET", "/api/suppliers/get/201"),
        ("supplier_create", {"supplier_code": "SUP-203", "name": "华北精工"}, "POST", "/api/suppliers/create"),
        ("supplier_update_status", {"id": 201, "status": 0}, "PATCH", "/api/suppliers/update-status/201"),
        ("part_query", {"id": 301}, "GET", "/api/parts/get/301"),
        ("part_by_supplier", {"supplier_id": 201}, "GET", "/api/parts/supplier/201"),
        ("part_page", {}, "GET", "/api/parts/page"),
        ("part_create", {"part_code": "PART-303", "name": "机油滤芯", "purchase_price": 18},
         "POST", "/api/parts/create"),
        ("order_create", {"order_data": ORDER_DATA}, "POST", "/api/orders/create"),
        ("order_update", {"id": 701, "order_data": ORDER_DATA}, "PUT", "/api/orders/update/701"),
        ("order_page", {}, "GET", "/api/orders/page"),
        ("order_get", {"id": 701}, "GET", "/api/orders/get/701"),
        ("order_search_details", {"part_name": "火花塞", "end_date": "2026-11-20"},
         "GET", "/api/orders/search-details"),
        ("order_statistics", {}, "GET", "/api/orders/statistics"),
        ("order_update_status", {"id": 701, "status": 1}, "PATCH", "/api/orders/update-status/701"),
        ("inventory_warning", {}, "GET", "/api/inventory/warning"),
        ("inventory_page", {}, "GET", "/api/inventory/page"),
        ("inventory_check", {}, "GET", "/api/inventory/check"),
        ("inventory_inbound", {"part_id": 301, "quantity": 10}, "POST", "/api/inventory/inbound"),
        ("inventory_outbound", {"part_id": 301, "quantity": 5}, "POST", "/api/inventory/outbound"),
        ("inventory_get", {"id": 401}, "GET", "/api/inventory/get/401"),
        ("warehouse_list", {}, "GET", "/api/warehouses"),
    ],
)
async def test_documented_erp_tools(requests_to_mock, tool, args, method, path):
    async with Client(mcp) as client:
        result = await client.call_tool(tool, args)
    assert json.loads(result.content[0].text)["code"] == 200
    checks = [] if method == "GET" else [("GET", "/openapi.json")]
    assert [(request.method, request.url.path) for request in requests_to_mock] == [*checks, (method, path)]


async def test_writes_visible_on_subsequent_reads(requests_to_mock):
    async with Client(mcp) as client:
        created = await client.call_tool("order_create", {"order_data": ORDER_DATA})
        duplicate = await client.call_tool("order_create", {"order_data": ORDER_DATA})
        orders = await client.call_tool("order_page", {"order_number": "PO-MCP-001"})
        assert json.loads(created.content[0].text)["data"]["totalAmount"] == 51
        assert json.loads(duplicate.content[0].text)["code"] == 409
        assert json.loads(orders.content[0].text)["data"]["total"] == 1

        await client.call_tool("inventory_inbound", {"part_id": 301, "quantity": 10})
        await client.call_tool("inventory_outbound", {"part_id": 301, "quantity": 5})
        invalid = await client.call_tool("inventory_outbound", {"part_id": 301, "quantity": 18})
        assert json.loads(invalid.content[0].text)["code"] == 409
        inventory = await client.call_tool("inventory_page", {"part_code": "PART-301"})
        assert json.loads(inventory.content[0].text)["data"]["records"][0]["currentQuantity"] == 17


async def test_writes_never_sent_to_nonlocal_services(requests_to_mock, monkeypatch):
    monkeypatch.setattr(mock_erp, "MOCK_ERP_BASE_URL", "https://elsewhere.invalid")
    async with Client(mcp) as client:
        result = await client.call_tool(
            "inventory_inbound", {"part_id": 301, "quantity": 10}, raise_on_error=False,
        )
    assert result.is_error
    assert "本机模拟接口" in result.content[0].text
    assert requests_to_mock == []


async def test_writes_require_mock_service_identity(monkeypatch):
    original = httpx.AsyncClient
    requests = []

    def other_local_service(request):
        requests.append(request.method)
        return httpx.Response(200, json={"info": {"title": "Production ERP"}})

    monkeypatch.setattr(mock_erp, "MOCK_ERP_BASE_URL", "http://127.0.0.1:9100")
    monkeypatch.setattr(
        mock_erp.httpx, "AsyncClient",
        lambda **kwargs: original(**kwargs, transport=httpx.MockTransport(other_local_service)),
    )
    async with Client(mcp) as client:
        result = await client.call_tool(
            "inventory_inbound", {"part_id": 301, "quantity": 10}, raise_on_error=False,
        )
    assert result.is_error
    assert "无法确认目标" in result.content[0].text
    assert requests == ["GET"]
