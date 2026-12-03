"""MCP 网关的本地模拟 ERP HTTP 客户端。"""

import httpx
from fastmcp.exceptions import ToolError
from pydantic import ValidationError

from src.mock_erp import schemas as mock

from .server_config import MOCK_ERP_BASE_URL


def mock_http_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url=MOCK_ERP_BASE_URL, timeout=10, trust_env=False)


async def send_request(http: httpx.AsyncClient, method: str, path: str, **kwargs):
    try:
        return await http.request(method, path, **kwargs)
    except httpx.TimeoutException:
        raise ToolError("模拟接口请求超时") from None
    except httpx.RequestError:
        raise ToolError("模拟接口连接失败，请检查本地模拟服务") from None


class MockERPClient:
    """为原有工具复用参数映射，业务请求统一发往模拟服务。"""

    async def request(self, method: str, path: str, params=None, json_data=None) -> dict:
        params = {key: value for key, value in (params or {}).items() if value is not None}
        async with mock_http_client() as http:
            if method != "GET":
                if http.base_url.host not in {"127.0.0.1", "localhost", "::1"}:
                    raise ToolError("模拟写操作仅支持本机模拟接口")
                identity = await send_request(http, "GET", "/openapi.json")
                try:
                    is_mock = (
                        identity.status_code == 200
                        and identity.json()["info"]["title"] == mock.MOCK_API_TITLE
                    )
                except (KeyError, TypeError, ValueError):
                    is_mock = False
                if not is_mock:
                    raise ToolError("无法确认目标为供应链模拟服务")
            response = await send_request(http, method, path, params=params, json=json_data)
        try:
            if response.status_code == 200:
                return mock.Success[object].model_validate_json(response.content).model_dump()
            if response.status_code in (400, 404, 409):
                error = mock.Failure.model_validate_json(response.content)
                if error.code == response.status_code:
                    return error.model_dump()
            if response.status_code == 422:
                return mock.Failure(code=422, message="模拟接口参数校验失败").model_dump()
        except ValidationError:
            raise ToolError("模拟接口返回的数据格式不正确") from None
        raise ToolError(f"模拟接口响应异常 (HTTP {response.status_code})")

    async def get(self, path: str, params=None):
        return await self.request("GET", path, params=params)

    async def post(self, path: str, json_data=None, params=None):
        return await self.request("POST", path, params=params, json_data=json_data)

    async def put(self, path: str, json_data=None):
        return await self.request("PUT", path, json_data=json_data)

    async def patch(self, path: str, params=None):
        return await self.request("PATCH", path, params=params)
