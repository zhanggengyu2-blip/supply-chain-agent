"""会话历史接口和标题写入的离线回归测试。"""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.agent import config as agent_config
from src.api_view import agent_loader as loader_module, conversation_title
from src.api_view.api import chat, history


OWNER = "history-user"
THREAD = "history-thread"
URL = f"/api/history/{THREAD}"


class ConversationCollection:
    """只模拟会话持久化使用的 MongoDB 操作。"""

    def __init__(self):
        self.documents = {}
        self.find_one_and_update = AsyncMock(side_effect=self._find_one_and_update)
        self.update_one = AsyncMock(side_effect=self._update_one)
        self.find = Mock(side_effect=self._find)

    def _matches(self, query):
        for document in self.documents.values():
            if all(
                document.get(key) not in value["$nin"]
                if isinstance(value, dict)
                else document.get(key) == value
                for key, value in query.items()
            ):
                yield document

    def _find_one_and_update(self, query, update, *, upsert=False, return_document=False):
        document = next(self._matches(query), None)
        if document is None:
            if not upsert:
                return None
            document = {"_id": query["thread_id"], **query, **update.get("$setOnInsert", {})}
            self.documents[document["thread_id"]] = document
            before = None
        else:
            before = dict(document)
        document.update(update.get("$set", {}))
        return dict(document) if return_document else before

    def _update_one(self, query, update):
        document = next(self._matches(query), None)
        if document is None:
            return SimpleNamespace(matched_count=0, modified_count=0)
        before = dict(document)
        document.update(update.get("$set", {}))
        for key, value in update.get("$max", {}).items():
            document[key] = max(document.get(key, value), value)
        return SimpleNamespace(matched_count=1, modified_count=int(before != document))

    def _find(self, query):
        def sorted_cursor(field, direction):
            rows = list(self._matches(query))
            rows.sort(key=lambda row: row[field], reverse=direction == -1)
            cursor = MagicMock()
            cursor.__aiter__.return_value = [dict(row) for row in rows]
            return cursor

        return SimpleNamespace(sort=sorted_cursor)


@pytest.fixture
def conversations(monkeypatch):
    collection = ConversationCollection()
    collection.documents[THREAD] = {
        "_id": "legacy-id",
        "thread_id": THREAD,
        "user_id": OWNER,
        "title": "历史标题",
        "created_at": "2026-11-29T01:00:00",
        "updated_at": "2026-11-29T02:00:00",
    }
    monkeypatch.setattr(loader_module, "get_db", lambda: SimpleNamespace(conversations=collection))
    return collection


@pytest.fixture
def client(conversations):
    app = FastAPI()
    app.include_router(history.router)
    app.include_router(chat.router)
    with TestClient(app) as test_client:
        yield test_client


def test_patch_trims_title_and_updates_fields_independently(client, conversations):
    pin = client.patch(URL, params={"user_id": OWNER}, json={"pinned": True})
    assert pin.status_code == 200
    assert pin.json()["title"] == "历史标题"
    assert pin.json()["pinned"] is True
    assert "title_source" not in conversations.documents[THREAD]

    max_length_title = "采" * 80
    rename = client.patch(URL, params={"user_id": OWNER}, json={"title": f"  {max_length_title} \n"})
    assert rename.status_code == 200
    assert rename.json()["title"] == max_length_title
    assert rename.json()["pinned"] is True

    unpin = client.patch(URL, params={"user_id": OWNER}, json={"pinned": False})
    assert unpin.status_code == 200
    assert unpin.json()["title"] == max_length_title
    assert unpin.json()["pinned"] is False


@pytest.mark.parametrize("payload", [{}, {"title": " \n\t"}, {"title": "采" * 81}])
def test_invalid_patch_is_rejected_before_writing(client, conversations, payload):
    response = client.patch(URL, params={"user_id": OWNER}, json=payload)

    assert response.status_code == 422
    conversations.find_one_and_update.assert_not_awaited()
    conversations.update_one.assert_not_awaited()


def test_patch_cannot_modify_another_users_conversation(client, conversations):
    response = client.patch(URL, params={"user_id": "another-user"}, json={"title": "别人的标题"})

    assert response.status_code == 404
    assert conversations.documents[THREAD]["title"] == "历史标题"


def test_history_defaults_legacy_pin_to_false_and_lists_pinned_first(client, conversations):
    conversations.documents["pinned"] = {
        **conversations.documents[THREAD],
        "_id": "pinned-id",
        "thread_id": "pinned",
        "pinned": True,
        "updated_at": "2026-11-29T01:00:00",
    }
    conversations.documents["older"] = {
        **conversations.documents[THREAD],
        "_id": "older-id",
        "thread_id": "older",
        "pinned": False,
        "updated_at": "2026-11-29T01:30:00",
    }

    response = client.get("/api/history", params={"user_id": OWNER})

    assert response.status_code == 200
    assert [(row["thread_id"], row["pinned"]) for row in response.json()["conversations"]] == [
        ("pinned", True), (THREAD, False), ("older", False)
    ]


async def test_manual_title_survives_followup_and_in_flight_auto_title(conversations, monkeypatch):
    loader = loader_module.agent_loader
    thread_id = "new-thread"
    model_started = asyncio.Event()
    finish_model = asyncio.Event()

    async def invoke_model(_):
        model_started.set()
        await finish_model.wait()
        return SimpleNamespace(content="延迟返回的自动标题")

    model = SimpleNamespace(ainvoke=AsyncMock(side_effect=invoke_model))
    monkeypatch.setattr(conversation_title, "get_llm", Mock(return_value=model))
    monkeypatch.setattr(loader, "get_display_messages", AsyncMock(return_value=[]))

    assert await loader.save_conversation(thread_id, OWNER) == "pending"
    async with asyncio.TaskGroup() as tasks:
        generate = tasks.create_task(conversation_title.generate_and_save_title(thread_id, OWNER, "查供应商"))
        await asyncio.wait_for(model_started.wait(), timeout=2)
        await loader.update_conversation(thread_id, OWNER, title="手动标题", pinned=True)
        finish_model.set()

    assert not generate.result()
    _, attempted_update = conversations.update_one.await_args.args
    assert attempted_update["$set"]["title"] == "延迟返回的自动标题"
    await loader.save_conversation(thread_id, OWNER)

    assert conversations.documents[thread_id]["title"] == "手动标题"
    assert conversations.documents[thread_id]["pinned"] is True


def test_chat_generates_title_for_first_clear_task_and_keeps_it(client, conversations, monkeypatch):
    loader = loader_module.agent_loader
    thread_id = "untitled-thread"
    model = SimpleNamespace(ainvoke=AsyncMock(side_effect=[
        SimpleNamespace(content="无明确任务"),
        SimpleNamespace(content="「供应商查询与范围核对」"),
    ]))
    monkeypatch.setattr(conversation_title, "get_llm", Mock(return_value=model))
    monkeypatch.setattr(agent_config, "LLM_API_KEY", "scripted-test")
    monkeypatch.setattr(loader, "initialize", AsyncMock())
    monkeypatch.setattr(loader, "get_display_messages", AsyncMock(side_effect=[
        [], [{"role": "user", "content": "你好"}],
    ]))

    async def mock_stream(**kwargs):
        yield chat.sse_event("done", {"thread_id": kwargs["thread_id"], "interrupted": False})

    monkeypatch.setattr(chat, "stream_chat_response", mock_stream)

    def send(message):
        response = client.post("/api/chat/stream", json={"thread_id": thread_id, "user_id": OWNER, "message": message})
        assert response.status_code == 200
        assert "event: done" in response.text
        return response.text

    assert "event: history_updated" not in send("你好")
    assert conversations.documents[thread_id]["title"] == "新对话"
    assert "event: history_updated" in send("查询前 20 家供应商，并说明查询范围")
    assert "event: history_updated" not in send("再查询 10 家供应商")

    assert conversations.documents[thread_id]["title"] == "供应商查询与范围核对"
    assert model.ainvoke.await_count == 2
