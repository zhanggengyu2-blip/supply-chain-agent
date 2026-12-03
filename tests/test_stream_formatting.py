"""仅包含空白的模型片段也承载 Markdown 结构，必须在 SSE 中保留。"""
import asyncio
import json
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import AsyncMock,patch
import pytest
from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, ToolMessage
from src.api_view.api import chat
from src.agent.backends.sandbox_manager import sandbox_manager

pytestmark=pytest.mark.unit

async def test_sse_and_saved_message_preserve_whitespace_chunks():
    pieces=['##',' ','采购调查','\n','\n','| 状态 | 结果 |','\n','| --- | --- |','\n','| 配置 | 缺失 |','\n']
    async def stream(**kwargs):
        for piece in pieces:
            yield (), 'messages', (AIMessageChunk(content=piece),{})
    session=SimpleNamespace(agent=SimpleNamespace(astream=stream, aget_state=AsyncMock(return_value=SimpleNamespace())),run_lock=asyncio.Lock())
    save=AsyncMock()
    with ExitStack() as stack:
        stack.enter_context(patch.object(chat.agent_loader,'get_session',AsyncMock(return_value=session)))
        stack.enter_context(patch.object(chat.agent_loader,'get_display_messages',AsyncMock(return_value=[])))
        stack.enter_context(patch.object(chat.agent_loader,'save_display_messages',save))
        for name in ('save_harness_trace','save_conversation'):
            stack.enter_context(patch.object(chat.agent_loader,name,AsyncMock()))
        stack.enter_context(patch.object(sandbox_manager,'acquire_lease',return_value=False))
        chunks=[s async for s in chat.stream_chat_response('格式测试','format-test')]
    events=[(s.splitlines()[0][7:],json.loads(s.splitlines()[1][6:])) for s in chunks]
    assert ''.join(v['content'] for k,v in events if k=='token')==''.join(pieces)
    assert save.await_args.args[1][-1]['content']==''.join(pieces)

async def test_only_reviewed_main_answer_becomes_visible():
    final_text = '| 状态 | 结果 |\n| --- | --- |\n| 查询 | 完成 |'

    async def stream(**kwargs):
        user = HumanMessage(**{key: kwargs['input']['messages'][0][key] for key in ('id', 'content')})
        task = AIMessage(id='task-step', content='', tool_calls=[{
            'id': 'task-id', 'name': 'task', 'args': {'description': '查询库存'},
        }])
        report = ToolMessage(content='采购子 Agent 查询报告', name='task', tool_call_id='task-id')
        draft = AIMessage(id='draft', content='正在组织草稿')
        revision = HumanMessage(content='内部修改意见', name='rubric_grader',
                                additional_kwargs={'lc_source': 'rubric_grader'})
        final = AIMessage(id='final', content=[
            {'type': 'reasoning', 'reasoning': '不向用户展示的模型思考'},
            {'type': 'text', 'text': final_text},
        ])
        yield (), 'messages', (task, {})
        yield ('tools:child',), 'messages', (AIMessageChunk(content='子 Agent 中间回复'), {})
        yield (), 'messages', (report, {})
        yield (), 'messages', (draft, {})
        yield (), 'values', {'messages': [user, task, report, draft]}
        yield (), 'custom', {'type': 'rubric_evaluation_start'}
        yield ('SafeRubricMiddleware.after_agent:grader',), 'messages', (AIMessageChunk(
            content='INTERNAL', tool_call_chunks=[{'name': 'GraderResponse', 'args': '{}', 'id': 'grader', 'index': 0}],
        ), {})
        yield (), 'messages', (revision, {})
        yield (), 'messages', (final, {})
        yield (), 'values', {'messages': [user, task, report, draft, revision, final]}

    session = SimpleNamespace(agent=SimpleNamespace(astream=stream, aget_state=AsyncMock(return_value=SimpleNamespace())), run_lock=asyncio.Lock())
    save = AsyncMock()
    with ExitStack() as stack:
        stack.enter_context(patch.object(chat.agent_loader, 'get_session', AsyncMock(return_value=session)))
        stack.enter_context(patch.object(chat.agent_loader, 'get_display_messages', AsyncMock(return_value=[])))
        stack.enter_context(patch.object(chat.agent_loader, 'save_display_messages', save))
        stack.enter_context(patch.object(chat.agent_loader, 'save_harness_trace', AsyncMock()))
        stack.enter_context(patch.object(sandbox_manager, 'acquire_lease', return_value=False))
        chunks = [part async for part in chat.stream_chat_response('边界测试', 'boundary-test')]
    events = [(part.splitlines()[0][7:], json.loads(part.splitlines()[1][6:])) for part in chunks]
    assert [data['content'] for kind, data in events if kind == 'token'] == [final_text]
    assert any(kind == 'phase' and data['phase'] == 'reviewing' for kind, data in events)
    assert [data['name'] for kind, data in events if kind == 'tool_start'] == ['task']
    assert next(data['content'] for kind, data in events if kind == 'tool_result') == '采购子 Agent 查询报告'
    for private_text in ('正在组织草稿', '内部修改意见', '子 Agent 中间回复', 'INTERNAL', '不向用户展示的模型思考'):
        assert private_text not in ''.join(chunks)
    stored = save.await_args.args[1][-1]
    assert stored['content'] == final_text
    assert stored['toolCalls'][0]['result'] == '采购子 Agent 查询报告'


async def test_failed_execution_saves_failure_without_publishing_model_draft():
    async def stream(**kwargs):
        yield (), 'messages', (AIMessageChunk(content='已读取的真实样本'), {})
        raise TimeoutError('PRIVATE_PROVIDER_MESSAGE_DO_NOT_EXPORT')
    session = SimpleNamespace(agent=SimpleNamespace(astream=stream, aget_state=AsyncMock(return_value=SimpleNamespace())), run_lock=asyncio.Lock())
    save = AsyncMock()
    with ExitStack() as stack:
        stack.enter_context(patch.object(chat.agent_loader, 'get_session', AsyncMock(return_value=session)))
        stack.enter_context(patch.object(chat.agent_loader, 'get_display_messages', AsyncMock(return_value=[])))
        stack.enter_context(patch.object(chat.agent_loader, 'save_display_messages', save))
        for name in ('save_harness_trace', 'save_conversation'):
            stack.enter_context(patch.object(chat.agent_loader, name, AsyncMock()))
        stack.enter_context(patch.object(sandbox_manager, 'acquire_lease', return_value=False))
        chunks = [s async for s in chat.stream_chat_response('失败测试', 'failed-test')]
    events = [(s.splitlines()[0][7:], json.loads(s.splitlines()[1][6:])) for s in chunks]
    assert events[-1] == ('done', {'thread_id': 'failed-test', 'interrupted': False, 'failed': True})
    assert next(data for kind, data in events if kind == 'error')['code'] == 'execution_failed'
    assert 'PRIVATE_PROVIDER_MESSAGE' not in ''.join(chunks)
    partial = save.await_args.args[1][-1]
    assert partial['execution_status'] == 'failed'
    assert '已读取的真实样本' not in ''.join(chunks)
    assert '已读取的真实样本' not in partial['content']
    assert '任务尚未完成' in partial['content']
    assert not session.run_lock.locked()
