"""
核心 SSE 流式对话 + 中断检测 + 中断恢复 + 展示消息持久化

关键设计：
- 双模式流: stream_mode=["messages", "values"], subgraphs=True
- 输出格式: (namespace, mode, data) 三元组
- 中断检测在 messages 处理之前（values 流优先）
- display_messages 实时累积（用户消息 + 助手回复 + 工具调用）
- SSE 事件协议: token / tool_start / tool_args / tool_result / tool_end / interrupt / done
"""
import asyncio
import json
import uuid
from contextlib import aclosing, suppress
from typing import AsyncGenerator
from datetime import datetime

from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import StreamingResponse
from langgraph.types import Command

from ..agent_loader import agent_loader
from ..conversation_title import generate_and_save_title
from ..execution_display import FinalReply, ToolTrace
from ...agent.schema import ChatRequest, ResumeRequest
from ...agent.log_utils import web_logger

router = APIRouter(prefix="/api/chat", tags=["chat"])


def sse_event(event: str, data: dict) -> str:
    """格式化 SSE 事件（严格遵循 event:/data: 协议）"""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _interrupt_data(interrupt):
    """提取实时对话和历史恢复共用的卡片字段。"""
    value = getattr(interrupt, "value", interrupt)
    if not isinstance(value, dict):
        return None
    if value.get("type") == "order_info_request":
        data = {
            "interrupt_type": "order_info_supplement",
            "missing_fields": value.get("missing_fields", []),
            "message": value.get("message", ""),
            "extracted_data": value.get("current_data", {}),
        }
    elif isinstance(actions := value.get("action_requests"), list):
        data = {
            "interrupt_type": "hitl_approval",
            "tool_name": value.get("tool_name", ""),
            "tool_args": actions,
            "order_data": actions,
        }
    else:
        return None
    if interrupt_id := getattr(interrupt, "id", None):
        data["interrupt_id"] = interrupt_id
    return data


def _unique_interrupts(interrupts):
    return list({getattr(item, "id", None) or id(item): item for item in interrupts}.values())


# Harness 阶段 → 前端展示文案
PHASE_LABELS = {
    "planning": "📝 规划中",
    "executing": "⚙️ 执行中",
    "reviewing": "🔍 审查中",
    "result": "📊 已完成",
    "thinking": "💭 思考中",
}


from ...agent.observability import traced_stream, traced_config, event


@traced_stream
async def stream_chat_response(
    message: str,
    thread_id: str,
    user_id: str = "default_user",
    username: str = "用户",
    resume_data: dict = None,
) -> AsyncGenerator[str, None]:
    """
    核心流式响应生成器

    双流模式（subgraphs=True 时输出为 3-tuple）：
    - (namespace, "values", data): 检测中断（interrupts 字段）
    - (namespace, "messages", data): 逐 token 输出 + 工具调用事件

    消息累积：
    - 实时将 assistant 回复追加到 display_messages
    - 流结束后持久化到 MongoDB
    """
    # 每个用户有独立 Agent（含 Proxy、中间件缓存和 SandboxManager 映射）。
    session = await agent_loader.get_session(user_id, username) ### 拿到能执行任务的 Agent
    config = traced_config(agent_loader.create_config(thread_id, user_id)) ### 主要负责给 LangGraph 的运行配置添加可观测性回调。Langfuse 追踪
    if resume_data is not None:
        decisions = resume_data.get('decisions', []) if isinstance(resume_data, dict) else []
        event('hitl.resume', approved=any(d.get('type')=='approve' for d in decisions if isinstance(d,dict)),
              rejected=any(d.get('type')=='reject' for d in decisions if isinstance(d,dict)))

    input_id = str(uuid.uuid4()) if resume_data is None else None
    final_reply = FinalReply(input_id)
    tool_trace = ToolTrace()
    tool_calls_buffer = tool_trace.rows
    display_messages = []
    assistant_id = str(uuid.uuid4())
    assistant_timestamp = datetime.now().isoformat()
    assistant_content = ""
    thinking_emitted = False
    phase = "thinking"  # 当前阶段: thinking → planning → executing → reviewing → result
    last_phase = "thinking"  # 上次已发射的阶段（去重）
    last_todos_sig = None  # 上次已发射的 todo 列表签名（去重）
    last_review_sig = None
    harness_trace: list = []  # Harness 阶段流转 trace（P3 可观测）

    # 同一用户的整个流串行运行，避免两个会话同时覆盖 /tmp、/workspace 中的文件。
    # ContextVar 让图表、文档、Skill 工具在并发用户之间取到正确的稳定 Proxy。
    from ...agent.backends.sandbox_holder import bind_sandbox, reset_sandbox
    from ...agent.backends.sandbox_manager import sandbox_manager
    from ...agent.runtime_context import bind_runtime, reset_runtime

    import time
    lock_started = time.perf_counter()
    await session.run_lock.acquire()
    event('request.lock_wait', duration_ms=(time.perf_counter()-lock_started)*1000)
    lease_acquired = sandbox_manager.acquire_lease(user_id)
    sandbox_token = bind_sandbox(user_id)
    runtime_tokens = bind_runtime(user_id, agent_loader.store)

    try:
        # 在锁内校验检查点，避免旧浏览器或断线后的普通消息跳过待审批操作。
        try:
            if resume_data is not None:
                await validate_resume(session.agent, config, resume_data)
            elif await _pending_interrupts(session.agent, config):
                raise HTTPException(status_code=409, detail="请先处理当前会话的待审批操作或补充信息")
        except HTTPException as error:
            code = "resume_rejected" if resume_data is not None else "chat_blocked"
            yield sse_event("error", {"code": code, "message": error.detail})
            yield sse_event("done", {"thread_id": thread_id, "interrupted": False, "failed": True})
            return

        display_messages = await agent_loader.get_display_messages(thread_id)
        if resume_data is not None:
            current_input = Command(resume={key: value for key, value in resume_data.items() if key != "interrupt_id"})
            previous = display_messages[-1] if display_messages else None
            if previous and previous["role"] == "assistant" and not previous["content"] and previous.get("toolCalls"):
                # 待审批时已经展示的调用，与恢复后返回的结果属于同一条回复。
                display_messages.pop()
                assistant_id = previous["id"]
                assistant_timestamp = previous["timestamp"]
                tool_trace.restore(previous["toolCalls"])
        else:
            display_messages.append({
                "id": input_id, "role": "user", "content": message,
                "timestamp": datetime.now().isoformat(),
            })
            current_input = {"messages": [{"id": input_id, "role": "user", "content": message}]}

        # 发射“深度思考”事件（前端展示思考动画）
        yield sse_event("thinking", {"status": "start"})

        async for namespace, chunk_type, chunk in session.agent.astream(
            input=current_input,
            config=config,
            stream_mode=["messages", "values", "custom"],
            subgraphs=True,
        ):
            # ===== 中断检测 + 结构化 Harness 状态读取（必须在 messages 处理之前）=====
            if chunk_type == "values":
                if isinstance(chunk, dict):
                    if not namespace and isinstance(chunk.get("messages"), list):
                        final_reply.root_messages = chunk["messages"]
                    if not namespace and chunk.get("review_decision"):
                        decision = chunk["review_decision"]
                        event('review.decision', review=decision.get('decision')=='review')
                        signature = json.dumps(decision, ensure_ascii=False, sort_keys=True)
                        if signature != last_review_sig:
                            last_review_sig = signature
                            harness_trace.append({"type": "review_decision", **decision,
                                                  "timestamp": datetime.now().isoformat()})
                    # --- 结构化阶段流转（来自 HarnessPhaseMiddleware 写入的 state.phase）---
                    new_phase = chunk.get("phase")
                    if new_phase and new_phase != last_phase:
                        last_phase = new_phase
                        phase = new_phase
                        label = PHASE_LABELS.get(new_phase, new_phase)
                        harness_trace.append({
                            "type": "phase",
                            "phase": new_phase,
                            "label": label,
                            "timestamp": datetime.now().isoformat(),
                        })
                        yield sse_event("phase", {
                            "phase": new_phase,
                            "label": label,
                        })

                    # --- 结构化 todo 列表（来自 TodoListMiddleware 的 write_todos 状态）---
                    todos = chunk.get("todos")
                    if todos is not None:
                        todos_sig = json.dumps(todos, ensure_ascii=False, sort_keys=True)
                        if todos_sig != last_todos_sig:
                            last_todos_sig = todos_sig
                            plan_items = [
                                {
                                    "id": f"todo-{i}",
                                    "content": t.get("content", ""),
                                    "status": t.get("status", "pending"),
                                }
                                for i, t in enumerate(todos)
                            ]
                            if plan_items:
                                yield sse_event("todo_update", {
                                    "phase": "planning",
                                    "todos": plan_items,
                                })

                    # --- 中断检测 ---
                    # LangGraph 使用 __interrupt__ 表示中断，同时兼容旧版状态键。
                    interrupts = chunk.get("__interrupt__") or chunk.get("interrupts")
                    if interrupts:
                        pending = _unique_interrupts(interrupts)
                        data = _interrupt_data(pending[0]) if len(pending) == 1 else None
                        # 将调用路径先保存，审批等待期间也能从历史读回。
                        if tool_calls_buffer:
                            display_messages.append({
                                "id": assistant_id,
                                "role": "assistant",
                                "content": "",
                                "toolCalls": tool_calls_buffer,
                                "timestamp": assistant_timestamp,
                            })
                        await agent_loader.save_display_messages(thread_id, display_messages)
                        await agent_loader.save_harness_trace(thread_id, harness_trace)
                        if data is not None:
                            yield sse_event("interrupt", data)
                        else:
                            yield sse_event("error", {"code": "unsupported_interrupt", "message": "当前任务存在工作台无法恢复的中断。"})
                        yield sse_event("done", {"thread_id": thread_id, "interrupted": True})
                        return
                continue

            # ===== Custom 流处理（评审器等中间件的结构化事件）=====
            if chunk_type == "custom":
                if isinstance(chunk, dict):
                    ev_type = chunk.get("type", "")
                    if ev_type == "rubric_evaluation_start":
                        event('grader.start')
                        # 评审器开始 grading → 进入审查阶段
                        if phase != "reviewing":
                            phase = "reviewing"
                            last_phase = "reviewing"
                            yield sse_event("phase", {"phase": "reviewing", "label": "🔍 审查中"})
                    elif ev_type == "rubric_evaluation_end":
                        event('grader.end', satisfied=chunk.get('result')=='satisfied', iteration=chunk.get('iteration',0))
                        # 评审器产出结构化判定 → 发射 review_result 事件
                        review_data = {
                            "verdict": chunk.get("result", ""),
                            "explanation": chunk.get("explanation", ""),
                            "criteria": chunk.get("criteria", []),
                            "iteration": chunk.get("iteration", 0),
                        }
                        harness_trace.append({
                            "type": "review",
                            **review_data,
                            "timestamp": datetime.now().isoformat(),
                        })
                        yield sse_event("review_result", {
                            "verdict": review_data["verdict"], "iteration": review_data["iteration"],
                        })
                continue

            # ===== Messages 流处理 =====
            if chunk_type == "messages":
                # 路由输出属于内部控制数据，不应作为助手回答
                # 或用户可见的工具调用展示。
                metadata = chunk[1] if isinstance(chunk, (tuple, list)) and len(chunk) > 1 else {}
                internal_grader = any(marker in str(namespace) for marker in ("RubricMiddleware", "rubric_grader"))
                if internal_grader or (isinstance(metadata, dict) and "review_router" in (metadata.get("tags") or [])):
                    continue
                # chunk 格式: (message_chunk, metadata_dict)
                if isinstance(chunk, (list, tuple)) and len(chunk) >= 1:
                    token = chunk[0]
                else:
                    token = chunk

                if token is None:
                    continue

                token_type = getattr(token, "type", "")
                if token_type in {"ai", "AIMessageChunk"}:
                    if not namespace:
                        final_reply.observe_model(token)
                    for kind, data in tool_trace.record_calls(token, namespace, metadata if isinstance(metadata, dict) else {}):
                        if not thinking_emitted:
                            yield sse_event("thinking", {"status": "end"})
                            thinking_emitted = True
                        yield sse_event(kind, data)
                elif token_type == "tool":
                    for kind, data in tool_trace.record_result(token):
                        if kind == "tool_result" and data["name"] == "write_todos":
                            args = tool_trace.by_id[data["id"]]["args"]
                            if args:
                                yield sse_event("todo_update", {
                                    "tool": data["name"], "args": args[:2000], "result": data["content"][:500],
                                })
                        yield sse_event(kind, data)

        # ===== 流正常结束 =====
        assistant_content = final_reply.finish()
        if assistant_content or tool_calls_buffer:
            display_messages.append({
                "id": assistant_id,
                "role": "assistant",
                "content": assistant_content,
                "toolCalls": tool_calls_buffer or None,
                "timestamp": assistant_timestamp,
            })

        await agent_loader.save_display_messages(thread_id, display_messages)
        await agent_loader.save_harness_trace(thread_id, harness_trace)

        if not thinking_emitted:
            yield sse_event("thinking", {"status": "end"})
        if assistant_content:
            yield sse_event("token", {"content": assistant_content, "source": "main"})
        yield sse_event("done", {"thread_id": thread_id, "interrupted": False})

    except Exception as e:
        web_logger.error(f"Stream error for thread {thread_id}: {e}", exc_info=True)
        # 失败时保留调用证据和失败状态，草稿不进入用户历史。
        partial = list(display_messages)
        partial.append({
            "id": assistant_id, "role": "assistant",
            "content": "本次执行中断，任务尚未完成。",
            "toolCalls": tool_calls_buffer or None,
            "execution_status": "failed", "timestamp": assistant_timestamp,
        })
        try:
            await agent_loader.save_display_messages(thread_id, partial)
            await agent_loader.save_harness_trace(thread_id, harness_trace)
        except Exception:
            web_logger.error("Could not persist interrupted execution")
        yield sse_event("error", {"code": "execution_failed",
            "message": "执行中断，本次任务未完成。已返回的数据仅为部分结果，请稍后重试。"})
        yield sse_event("done", {"thread_id": thread_id, "interrupted": False, "failed": True})
    finally:
        reset_runtime(runtime_tokens)
        reset_sandbox(sandbox_token)
        if lease_acquired:
            sandbox_manager.release_lease(user_id)
        session.run_lock.release()


async def _stream_with_title(
    stream: AsyncGenerator[str, None], thread_id: str, user_id: str, message: str,
) -> AsyncGenerator[str, None]:
    title_task = asyncio.create_task(generate_and_save_title(thread_id, user_id, message))
    try:
        async with aclosing(stream) as events:
            async for chunk in events:
                if chunk.startswith("event: done\n") and await title_task:
                    yield sse_event("history_updated", {"thread_id": thread_id})
                yield chunk
    finally:
        title_task.cancel()
        with suppress(asyncio.CancelledError):
            await title_task


@router.post("/stream")
async def chat_stream(request: ChatRequest):
    """SSE 流式对话端点"""
    from ...agent.config import LLM_API_KEY
    if not LLM_API_KEY:
        raise HTTPException(status_code=503, detail="尚未配置模型 API Key，请在本项目 .env 填写 DEEPSEEK_API_KEY 并重启后端")
    await agent_loader.initialize() ###先把 Agent 需要的共享存储设施准备好，后面再按需创建具体用户的 Agent

    thread_id = request.thread_id or agent_loader.generate_thread_id()  # 前端未传入 thread_id 时，生成新的 UUID 作为会话 ID。
    # 在流开始时就记录归属，确保在中断后 resume 能找到同一个用户沙箱。
    try:
        title_source = await agent_loader.save_conversation(thread_id, request.user_id)
    except PermissionError as error:
        raise HTTPException(status_code=403, detail="该会话不属于当前用户") from error

    stream = stream_chat_response(
        message=request.message,
        thread_id=thread_id,
        user_id=request.user_id,
        username=request.username,
    )
    if title_source in {None, "pending"}:
        stream = _stream_with_title(stream, thread_id, request.user_id, request.message)

    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Thread-Id": thread_id,
            "X-Accel-Buffering": "no",
        },
    ) ###返回 SSE 流响应，前端可通过 EventSource 接收实时消息和事件


def _collect_snapshot_interrupts(snapshot):
    yield from getattr(snapshot, "interrupts", ())
    for task in getattr(snapshot, "tasks", ()):
        yield from getattr(task, "interrupts", ())
        nested = getattr(task, "state", None)
        if nested is not None and not isinstance(nested, dict):
            yield from _collect_snapshot_interrupts(nested)


async def _pending_interrupts(agent, config):
    try:
        snapshot = await agent.aget_state(config, subgraphs=True)
    except Exception as error:
        web_logger.warning("Could not read chat checkpoint (%s)", type(error).__name__)
        raise HTTPException(status_code=503, detail="暂时无法读取会话状态，请重试") from error
    return _unique_interrupts(_collect_snapshot_interrupts(snapshot))


async def validate_resume(agent, config, payload):
    """根据最新检查点中的实际中断校验恢复请求。"""
    interrupts = await _pending_interrupts(agent, config)
    if not interrupts:
        raise HTTPException(status_code=409, detail="会话没有待恢复的中断")
    if len(interrupts) != 1:
        raise HTTPException(status_code=409, detail="存在多个独立中断，当前工作台尚不支持同时恢复")
    interrupt = interrupts[0]
    if (expected_id := payload.get("interrupt_id")) and expected_id != getattr(interrupt, "id", None):
        raise HTTPException(status_code=409, detail="审批申请已经变更，请重新查看")
    data = _interrupt_data(interrupt)
    if data is None:
        raise HTTPException(status_code=409, detail="不支持的中断格式")
    if data["interrupt_type"] == "hitl_approval":
        decisions = payload.get("decisions", [])
        actions = data["order_data"]
        if len(decisions) != len(actions):
            raise HTTPException(status_code=422, detail="审批决定数量必须与待审批工具数量一致")
        review_configs = interrupt.value.get("review_configs", [])
        for index, decision in enumerate(decisions):
            allowed = review_configs[index].get("allowed_decisions", []) if index < len(review_configs) else ["approve", "reject"]
            if decision["type"] not in allowed:
                raise HTTPException(status_code=422, detail="此中断不允许该审批决定")
    elif not payload.get("supplement"):
        raise HTTPException(status_code=422, detail="此中断需要补充信息")


async def _conversation_owner(thread_id: str, user_id: str | None) -> str:
    owner = await agent_loader.get_conversation_user_id(thread_id)
    if owner is None or (user_id is not None and owner != user_id):
        raise HTTPException(status_code=404, detail="会话不存在")
    return owner


@router.post("/{thread_id}/resume")
async def chat_resume(thread_id: str, request: ResumeRequest, user_id: str | None = None):
    """中断恢复端点"""
    await agent_loader.initialize()
    owner = await _conversation_owner(thread_id, user_id)
    session = await agent_loader.get_session(owner)
    resume_data = request.resume_data.model_dump(exclude_none=True)
    await validate_resume(session.agent, agent_loader.create_config(thread_id, owner), resume_data)

    return StreamingResponse(
        stream_chat_response(
            message="",
            thread_id=thread_id,
            user_id=owner,
            resume_data=resume_data,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Thread-Id": thread_id,
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/{thread_id}/state")
async def chat_state(thread_id: str, response: Response, user_id: str | None = None):
    """返回历史会话的实际待恢复中断和前端卡片所需数据。"""
    response.headers["Cache-Control"] = "no-store"
    try:
        await agent_loader.initialize()
        owner = await _conversation_owner(thread_id, user_id)
        session = await agent_loader.get_session(owner)
        async with session.run_lock:
            interrupts = await _pending_interrupts(session.agent, agent_loader.create_config(thread_id, owner))
    except HTTPException:
        raise
    except Exception as error:
        web_logger.warning("Could not read conversation state (%s)", type(error).__name__)
        raise HTTPException(status_code=503, detail="暂时无法读取会话状态，请重试") from error
    return {
        "thread_id": thread_id,
        "interrupted": bool(interrupts),
        "interrupt_data": _interrupt_data(interrupts[0]) if len(interrupts) == 1 else None,
    }


@router.get("/{thread_id}/history")
async def chat_history(thread_id: str):
    """获取对话消息历史"""
    messages = await agent_loader.get_display_messages(thread_id)
    return {"thread_id": thread_id, "messages": messages}
