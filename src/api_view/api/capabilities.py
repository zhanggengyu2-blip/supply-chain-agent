"""为工作台提供只读的项目能力目录。"""

import asyncio
import re
from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel

from ...agent.config import SKILLS_DIR
from ...agent.progressive_skills import SkillCatalog
from ...agent.subagents.loader import GENERAL_PURPOSE_NAME, build_subagent_specs, load_subagent_configs
from ...agent.tool_policy import ERP_READ_TOOLS, MOCK_WRITE_TOOLS, select_tools
from ...agent.tools.mcp_client import discover_mcp_tools

router = APIRouter(prefix="/api/capabilities", tags=["capabilities"])
MCP_TOOL_NAMES = ERP_READ_TOOLS | MOCK_WRITE_TOOLS
FRONT_MATTER = re.compile(r"\A---[ \t]*\r?\n.*?^---[ \t]*(?:\r?\n|\Z)", re.MULTILINE | re.DOTALL)
TOOL_REFERENCE = re.compile(r"`([a-z][a-z0-9_]*)`")


class SkillInfo(BaseModel):
    id: str
    name: str
    description: str
    source: Literal["builtin"] = "builtin"
    content: str
    tool_names: list[str]


class ToolInfo(BaseModel):
    name: str
    description: str
    access: Literal["read", "mock_write"]
    input_schema: dict[str, Any]


class SubagentInfo(BaseModel):
    name: str
    description: str
    source: Literal["config", "framework"]
    tool_names: list[str]


class CapabilityCatalog(BaseModel):
    skills: list[SkillInfo]
    tools: list[ToolInfo]
    subagents: list[SubagentInfo]
    tools_available: bool


def _project_skills() -> list[SkillInfo]:
    # 工作台尚无登录鉴权，目录只展示随项目发布的内置技能文档。
    catalog = SkillCatalog(SKILLS_DIR)
    entries, _ = catalog.entries()
    skills = []
    for entry in entries:
        try:
            document, _ = catalog.read(entry["id"])
        except (OSError, UnicodeError, ValueError):
            # 文件可能在扫描目录与读取正文之间发生变化。
            continue
        content = FRONT_MATTER.sub("", document, count=1).strip()
        references = dict.fromkeys(TOOL_REFERENCE.findall(content))
        skills.append(SkillInfo(
            **entry, content=content, tool_names=[name for name in references if name in MCP_TOOL_NAMES],
        ))
    return skills


@router.get("")
async def get_capabilities(refresh: bool = False) -> CapabilityCatalog:
    """查询项目内置 Skill、MCP 工具契约及子 Agent 可用的 MCP 工具。"""
    discovered, skills, configs = await asyncio.gather(
        discover_mcp_tools(force_refresh=refresh),
        asyncio.to_thread(_project_skills),
        asyncio.to_thread(load_subagent_configs),
    )
    allowed = [
        tool for tool in select_tools(discovered or [], allow_mock_writes=True)
        if tool.name in MCP_TOOL_NAMES
    ]
    tools = []
    for tool in sorted(allowed, key=lambda item: item.name):
        schema = tool.args_schema
        tools.append(ToolInfo(
            name=tool.name,
            description=tool.description,
            access="mock_write" if tool.name in MOCK_WRITE_TOOLS else "read",
            input_schema=schema if isinstance(schema, dict) else tool.get_input_schema().model_json_schema(),
        ))

    subagents = [
        SubagentInfo(
            name=spec["name"],
            description=spec["description"],
            source="framework" if spec["name"] == GENERAL_PURPOSE_NAME else "config",
            tool_names=[tool.name for tool in select_tools(spec["tools"])],
        )
        for spec in build_subagent_specs(configs, allowed)
    ]
    return CapabilityCatalog(skills=skills, tools=tools, subagents=subagents, tools_available=discovered is not None)
