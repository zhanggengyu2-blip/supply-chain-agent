"""能力目录 HTTP 接口的离线测试。"""

from unittest.mock import AsyncMock, call

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from langchain_core.tools import StructuredTool
from pydantic import BaseModel

from src.api_view.api import capabilities


URL = "/api/capabilities"


class PageArgs(BaseModel):
    size: int = 10


def make_tool(name, *, schema=PageArgs, metadata=None):
    def never_run(size: int = 10) -> str:
        pytest.fail(f"能力目录不应执行工具 {name}")

    return StructuredTool(
        name=name, description=f"{name} 用途", args_schema=schema, func=never_run, metadata=metadata,
    )


@pytest.fixture
def discovery(monkeypatch):
    operation = AsyncMock(return_value=[])
    monkeypatch.setattr(capabilities, "discover_mcp_tools", operation)
    return operation


@pytest.fixture
def client(discovery):
    app = FastAPI()
    app.include_router(capabilities.router)
    with TestClient(app) as test_client:
        yield test_client


def test_catalog_filters_tools_and_describes_readonly_subagent_access(client, discovery, monkeypatch):
    supplier_schema = {"type": "object", "properties": {"name": {"type": "string"}}}
    discovery.return_value = [
        make_tool("supplier_page", schema=supplier_schema),
        make_tool("part_by_supplier"),
        make_tool("order_create", metadata={"_meta": {"supply_chain_mock_write": True, "private": "secret"}}),
        make_tool("inventory_inbound"),
        make_tool("order_update", metadata={"_meta": {"supply_chain_mock_write": "true"}}),
        make_tool("list_skills"),
        make_tool("unregistered_tool"),
    ]
    configs = capabilities.load_subagent_configs()
    analyst = next(config for config in configs if config["name"] == "procurement-analyst")
    analyst["tools"].append("order_create")
    analyst["system_prompt"] = "private test prompt"
    monkeypatch.setattr(capabilities, "load_subagent_configs", lambda: configs)

    response = client.get(URL)

    assert response.status_code == 200
    catalog = response.json()
    assert set(catalog) == {"skills", "tools", "subagents", "tools_available"}
    assert catalog["tools_available"] is True
    tools = {tool["name"]: tool for tool in catalog["tools"]}
    assert {name: tool["access"] for name, tool in tools.items()} == {
        "supplier_page": "read", "part_by_supplier": "read", "order_create": "mock_write",
    }
    assert all(set(tool) == {"name", "description", "access", "input_schema"} for tool in tools.values())
    assert tools["supplier_page"]["input_schema"] == supplier_schema
    assert tools["part_by_supplier"]["input_schema"]["properties"]["size"]["default"] == 10

    subagents = {agent["name"]: agent for agent in catalog["subagents"]}
    assert all(set(agent) == {"name", "description", "source", "tool_names"} for agent in subagents.values())
    assert set(subagents["procurement-analyst"]["tool_names"]) == {"supplier_page", "part_by_supplier"}
    assert subagents["procurement-order"]["tool_names"] == ["supplier_page"]
    assert subagents["procurement-analyst"]["source"] == "config"
    assert subagents["general-purpose"]["source"] == "framework"
    assert set(subagents["general-purpose"]["tool_names"]) == {"supplier_page", "part_by_supplier"}
    assert "private test prompt" not in response.text


def test_catalog_distinguishes_unavailable_discovery_from_empty_result(client, discovery):
    discovery.side_effect = [None, []]

    unavailable = client.get(URL)
    empty = client.get(URL, params={"refresh": True})

    assert unavailable.status_code == empty.status_code == 200
    assert unavailable.json()["tools_available"] is False
    assert empty.json()["tools_available"] is True
    for response in (unavailable, empty):
        assert response.json()["tools"] == []
        assert response.json()["skills"]
        assert response.json()["subagents"]
        assert all(agent["tool_names"] == [] for agent in response.json()["subagents"])
    assert discovery.await_args_list == [call(force_refresh=False), call(force_refresh=True)]


def test_catalog_exposes_builtin_skill_body_and_recognized_references(client, discovery, monkeypatch, tmp_path):
    monkeypatch.setattr(capabilities, "SKILLS_DIR", tmp_path)
    discovery.return_value = [make_tool("supplier_page"), make_tool("warehouse_list")]
    skill = tmp_path / "sample" / "SKILL.md"
    skill.parent.mkdir()
    body = "## 查询\n\n用 `supplier_page` 和 `warehouse_list`，`supplier_page` 可分页。传入 `name`，忽略 `unknown_tool`。"
    skill.write_text(
        "---\nname: 查询说明\ndescription: 模拟查询帮助\neditor_note: 私有元数据\n---\n\n" + body + "\n",
        encoding="utf-8",
    )

    response = client.get(URL)

    assert response.status_code == 200
    assert response.json()["skills"] == [{
        "id": "builtin/sample/SKILL.md",
        "name": "查询说明",
        "description": "模拟查询帮助",
        "source": "builtin",
        "content": body,
        "tool_names": ["supplier_page", "warehouse_list"],
    }]
