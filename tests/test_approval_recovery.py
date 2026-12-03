"""使用进程内 LangGraph 检查点回归审批恢复。"""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.types import Interrupt, interrupt

from src.agent import config as agent_config
from src.agent.backends.sandbox_manager import sandbox_manager
from src.api_view.api import chat


OWNER = "approval-user"
THREAD = "approval-thread"
STATE = f"/api/chat/{THREAD}/state"
RESUME = f"/api/chat/{THREAD}/resume"
ACTIONS = [
    {"name": "order_create", "args": {"order_data": "{}"}},
    {"name": "inventory_inbound", "args": {"part_id": 301, "quantity": 2}},
]


def parse_events(response):
    events = []
    for event in response.text.strip().split("\n\n"):
        name, data = event.split("\n", 1)
        events.append((name.removeprefix("event: "), json.loads(data.removeprefix("data: "))))
    return events


def resume_request(interrupt_id, decisions=2):
    return {"resume_data": {
        "interrupt_id": interrupt_id,
        "decisions": [{"type": "approve"} for _ in range(decisions)],
    }}


@pytest.fixture
def approval_api(monkeypatch):
    session = SimpleNamespace(agent=None, run_lock=asyncio.Lock())
    saves = AsyncMock()
    monkeypatch.setattr(agent_config, "LLM_API_KEY", "scripted-test")
    monkeypatch.setattr(chat.agent_loader, "initialize", AsyncMock())
    monkeypatch.setattr(chat.agent_loader, "get_session", AsyncMock(return_value=session))
    monkeypatch.setattr(chat.agent_loader, "get_conversation_user_id", AsyncMock(return_value=OWNER))
    monkeypatch.setattr(chat.agent_loader, "get_display_messages", AsyncMock(return_value=[]))
    monkeypatch.setattr(chat.agent_loader, "save_display_messages", saves)
    monkeypatch.setattr(chat.agent_loader, "save_harness_trace", AsyncMock())
    monkeypatch.setattr(chat.agent_loader, "save_conversation", AsyncMock(return_value="generated"))
    monkeypatch.setattr(sandbox_manager, "acquire_lease", lambda *_: False)
    app = FastAPI()
    app.include_router(chat.router)
    with TestClient(app) as client:
        yield client, session, saves


@pytest.mark.parametrize("nested", [False, True])
@pytest.mark.parametrize("decision", ["approve", "reject"])
def test_live_interrupt_matches_reopened_state_and_resumes_once(approval_api, nested, decision):
    client, session, saves = approval_api
    resumed = []

    def approval(_):
        result = interrupt({"action_requests": ACTIONS, "internal_metadata": "private"})
        resumed.append(result)
        return {}

    graph = StateGraph(MessagesState)
    graph.add_node("approval", approval)
    graph.add_edge(START, "approval")
    graph.add_edge("approval", END)
    if nested:
        parent = StateGraph(MessagesState)
        parent.add_node("subagent", graph.compile())
        parent.add_edge(START, "subagent")
        parent.add_edge("subagent", END)
        graph = parent
    session.agent = graph.compile(checkpointer=InMemorySaver())

    first = client.post("/api/chat/stream", json={"message": "提交审批", "thread_id": THREAD, "user_id": OWNER})
    live = next(data for name, data in parse_events(first) if name == "interrupt")
    interrupt_id = live["interrupt_id"]
    assert interrupt_id
    assert saves.await_count == 1

    reopened = client.get(STATE, params={"user_id": OWNER})
    assert reopened.headers["cache-control"] == "no-store"
    assert reopened.json() == {"thread_id": THREAD, "interrupted": True, "interrupt_data": live}
    assert live["order_data"] == ACTIONS
    assert "private" not in reopened.text

    blocked = client.post("/api/chat/stream", json={"message": "绕过前一条审批", "thread_id": THREAD, "user_id": OWNER})
    assert dict(parse_events(blocked))["error"]["code"] == "chat_blocked"
    assert client.get(STATE).json()["interrupt_data"] == live
    assert saves.await_count == 1

    assert client.post(RESUME, json=resume_request("previous-approval")).status_code == 409
    assert client.post(RESUME, json=resume_request(interrupt_id, decisions=1)).status_code == 422
    assert resumed == []

    decisions = [{"type": decision}, {"type": decision}]
    attempt = {"resume_data": {"decisions": decisions, "interrupt_id": interrupt_id}}
    completed = client.post(RESUME, params={"user_id": OWNER}, json=attempt)
    assert parse_events(completed)[-1] == ("done", {"thread_id": THREAD, "interrupted": False})
    assert resumed == [{"decisions": decisions}]
    assert client.get(STATE).json()["interrupt_data"] is None
    assert client.post(RESUME, json=attempt).status_code == 409


def test_resumed_tool_result_updates_the_original_history_row(approval_api, monkeypatch):
    client, session, _ = approval_api
    history = []

    async def save_messages(_, messages):
        history[:] = messages

    monkeypatch.setattr(chat.agent_loader, "save_display_messages", save_messages)
    monkeypatch.setattr(chat.agent_loader, "get_display_messages", AsyncMock(side_effect=lambda _: list(history)))

    def propose(_):
        return {"messages": [AIMessage(content="", tool_calls=[{
            "id": "inbound-call", "name": "inventory_inbound", "args": {"part_id": 301, "quantity": 2},
        }])]}

    def approval(_):
        result = interrupt({"action_requests": [ACTIONS[1]]})
        assert result == {"decisions": [{"type": "reject"}]}
        return {"messages": [ToolMessage(content="rejected", name="inventory_inbound", tool_call_id="inbound-call")]}

    graph = StateGraph(MessagesState)
    graph.add_node("propose", propose)
    graph.add_node("approval", approval)
    graph.add_node("reply", lambda _: {"messages": [AIMessage(content="已拒绝入库。")]})
    graph.add_edge(START, "propose")
    graph.add_edge("propose", "approval")
    graph.add_edge("approval", "reply")
    graph.add_edge("reply", END)
    session.agent = graph.compile(checkpointer=InMemorySaver())

    request = {"message": "入库 2 件", "thread_id": THREAD, "user_id": OWNER}
    paused = dict(parse_events(client.post("/api/chat/stream", json=request)))["interrupt"]
    assistant_id = history[-1]["id"]
    assert history[-1]["toolCalls"][0]["id"] == "inbound-call"
    payload = {"resume_data": {"interrupt_id": paused["interrupt_id"], "decisions": [{"type": "reject"}]}}
    events = dict(parse_events(client.post(RESUME, json=payload)))
    assert events["token"]["content"] == "已拒绝入库。"
    assert events["tool_result"]["id"] == "inbound-call"
    assert "tool_start" not in events
    assert len(history) == 2
    updated = history[-1]
    assert updated["id"] == assistant_id
    assert updated["content"] == "已拒绝入库。"
    assert len(updated["toolCalls"]) == 1
    tool = updated["toolCalls"][0]
    assert tool["status"] == "done"
    assert tool["result"] == "rejected"
    assert json.loads(tool["args"]) == {"part_id": 301, "quantity": 2}


def test_resume_rechecks_identity_inside_lock_without_running_stale_action(approval_api):
    client, session, saves = approval_api
    calls = []

    async def checkpoint(*_, **__):
        calls.append(session.run_lock.locked())
        current_id = "new-approval" if calls[-1] else "old-approval"
        return SimpleNamespace(interrupts=[Interrupt({"action_requests": ACTIONS}, id=current_id)])

    stream = AsyncMock()
    session.agent = SimpleNamespace(aget_state=checkpoint, astream=stream)

    response = client.post(RESUME, json=resume_request("old-approval"))

    assert calls == [False, True]
    assert dict(parse_events(response))["error"]["code"] == "resume_rejected"
    assert dict(parse_events(response))["done"]["failed"] is True
    stream.assert_not_called()
    saves.assert_not_awaited()


def test_state_keeps_pending_supplement_and_independent_interrupts_distinct(approval_api):
    client, session, _ = approval_api
    supplement = Interrupt({
        "type": "order_info_request", "missing_fields": ["quantity"], "current_data": {"partId": 301},
    }, id="supplement")
    second = Interrupt({"action_requests": ACTIONS}, id="approval")
    checkpoint = AsyncMock(side_effect=[
        SimpleNamespace(interrupts=[supplement]),
        SimpleNamespace(interrupts=[supplement, second]),
        SimpleNamespace(interrupts=[supplement, second]),
    ])
    session.agent = SimpleNamespace(aget_state=checkpoint)

    assert client.get(STATE).json()["interrupt_data"] == {
        "interrupt_type": "order_info_supplement", "interrupt_id": "supplement",
        "missing_fields": ["quantity"], "extracted_data": {"partId": 301}, "message": "",
    }
    assert client.get(STATE).json() == {"thread_id": THREAD, "interrupted": True, "interrupt_data": None}
    assert client.post(RESUME, json=resume_request("approval")).status_code == 409


def test_state_distinguishes_no_approval_from_checkpoint_failure_and_checks_owner(approval_api):
    client, session, _ = approval_api
    checkpoint = AsyncMock(side_effect=[SimpleNamespace(next=("next_node",)), RuntimeError("private")])
    session.agent = SimpleNamespace(aget_state=checkpoint)

    assert client.get(STATE, params={"user_id": "different-user"}).status_code == 404
    assert client.post(RESUME, params={"user_id": "different-user"}, json=resume_request("old")).status_code == 404
    assert client.get(STATE).json() == {"thread_id": THREAD, "interrupted": False, "interrupt_data": None}
    failure = client.get(STATE)
    assert failure.status_code == 503
    assert "private" not in failure.text
    assert checkpoint.await_count == 2
