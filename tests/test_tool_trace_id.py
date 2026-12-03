"""Checks per-call trace identity through SSE and conversation history."""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, ToolMessage
from langchain_core.messages.tool import tool_call_chunk

from src.agent.backends.sandbox_manager import sandbox_manager
from src.api_view.api import chat

pytestmark = pytest.mark.unit


async def test_same_name_tool_traces_match_ids_when_chunks_and_results_interleave(monkeypatch):
    tool_name = "inventory_page"
    expected_args = {"stock-sh": {"warehouse_code": "SH"}, "stock-gz": {"warehouse_code": "GZ"}}
    gz_result = ToolMessage(name=tool_name, tool_call_id="stock-gz", content="广州仓库存结果")
    sh_result = ToolMessage(name=tool_name, tool_call_id="stock-sh", content="上海仓库存结果")
    model_meta = {"langgraph_node": "model", "langgraph_checkpoint_ns": "model:turn-1"}
    tools_meta = {"langgraph_node": "tools", "langgraph_checkpoint_ns": "tools:turn-1"}
    prompt = "查询上海仓与广州仓库存"
    answer = AIMessage(id="assistant-final", content="两地库存已查询。")

    async def stream(**_kwargs):
        # The provider sends the IDs on the first chunks only; later pieces use indices.
        for call in (
            tool_call_chunk(index=0, name=tool_name, id="stock-sh", args='{"warehouse_code":"'),
            tool_call_chunk(index=1, name=tool_name, id="stock-gz", args='{"warehouse_code":"'),
            tool_call_chunk(index=0, args="SH"),
            tool_call_chunk(index=1, args="GZ"),
            tool_call_chunk(index=1, args='"}'),
            tool_call_chunk(index=0, args='"}'),
        ):
            chunk = AIMessageChunk(id="model-call-turn-1", content="", tool_call_chunks=[call])
            yield (), "messages", (chunk, model_meta)
        yield (), "messages", (gz_result, tools_meta)
        yield (), "messages", (sh_result, tools_meta)
        yield (), "messages", (answer, model_meta)
        request = AIMessage(
            id="model-call-turn-1",
            content="",
            tool_calls=[
                {"name": tool_name, "id": call_id, "args": args}
                for call_id, args in expected_args.items()
            ],
        )
        yield (), "values", {"messages": [HumanMessage(content=prompt), request, gz_result, sh_result, answer]}

    session = SimpleNamespace(agent=SimpleNamespace(astream=stream, aget_state=AsyncMock(return_value=SimpleNamespace())), run_lock=asyncio.Lock())
    save_messages = AsyncMock()
    monkeypatch.setattr(chat.agent_loader, "get_session", AsyncMock(return_value=session))
    monkeypatch.setattr(chat.agent_loader, "get_display_messages", AsyncMock(return_value=[]))
    monkeypatch.setattr(chat.agent_loader, "save_display_messages", save_messages)
    monkeypatch.setattr(chat.agent_loader, "save_harness_trace", AsyncMock())
    monkeypatch.setattr(sandbox_manager, "acquire_lease", lambda _user_id: False)

    stream_response = chat.stream_chat_response.__wrapped__
    frames = [frame async for frame in stream_response(prompt, "parallel-tool-test")]
    events = [(frame.splitlines()[0][7:], json.loads(frame.splitlines()[1][6:])) for frame in frames]

    assert [(data["id"], data["name"]) for kind, data in events if kind == "tool_start"] == [
        ("stock-sh", tool_name), ("stock-gz", tool_name),
    ]
    streamed_args = {}
    for kind, data in events:
        if kind == "tool_args":
            call_id = data["id"]
            streamed_args[call_id] = streamed_args.get(call_id, "") + data["args"]
    assert {call_id: json.loads(args) for call_id, args in streamed_args.items()} == expected_args

    results = [("stock-gz", gz_result.content), ("stock-sh", sh_result.content)]
    assert [(data["id"], data["content"]) for kind, data in events if kind == "tool_result"] == results
    assert [data["id"] for kind, data in events if kind == "tool_end"] == [call_id for call_id, _ in results]
    assert not any(kind == "error" for kind, _ in events)

    saved = save_messages.await_args.args[1][-1]
    assert saved["role"] == "assistant" and saved["content"] == answer.content
    assert {entry["id"]: json.loads(entry["args"]) for entry in saved["toolCalls"]} == expected_args
    assert {entry["id"]: entry["result"] for entry in saved["toolCalls"]} == dict(results)
    assert all(entry["status"] == "done" for entry in saved["toolCalls"])
