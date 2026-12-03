"use client";

import { useState, useCallback, useRef } from "react";
import { v4 as uuidv4 } from "uuid";
import { ChatMessage, ToolCallInfo, SSEEvent, InterruptData, ResumeAction, TodoItem } from "@/lib/types";
import { getChatState, getMessages, streamChat, resumeChat } from "@/lib/api";
import { useSSE, type StreamRequest } from "./useSSE";
import { todoStatus } from "@/lib/todo-status";

const USER_ID = "user-001";
const USERNAME = "采购管理员";

type ApprovalState =
  | { status: "ready" | "checking" | "unavailable" }
  | { status: "pending"; data: InterruptData | null };

interface ChatRun {
  done: boolean;
  failed: boolean;
  interrupted: boolean;
  receivedInterrupt: boolean;
}

async function readApproval(threadId: string, signal: AbortSignal, allowMissing = false): Promise<ApprovalState> {
  try {
    const state = await getChatState(threadId, signal);
    if (!state) return { status: allowMissing ? "ready" : "unavailable" };
    if (state.thread_id !== threadId || typeof state.interrupted !== "boolean") {
      return { status: "unavailable" };
    }
    return state.interrupted ? { status: "pending", data: state.interrupt_data?.interrupt_id ? state.interrupt_data : null } : { status: "ready" };
  } catch {
    return { status: "unavailable" };
  }
}

function historyMessages(history: Record<string, unknown>[]): ChatMessage[] {
  return history.map((message, index) => ({
    id: (message.id as string) || `msg-${index}`,
    role: message.role === "user" ? "user" : "assistant",
    content: (message.content as string) || "",
    source: message.source as string | undefined,
    toolCalls: message.toolCalls as ChatMessage["toolCalls"],
    timestamp: (message.timestamp as number) || Date.now(),
  }));
}

export function useChat(onHistoryUpdated?: () => void) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [streaming, setStreaming] = useState(false);
  const [thinking, setThinking] = useState(false);
  const [reviewing, setReviewing] = useState(false);
  const [approval, setApproval] = useState<ApprovalState>({ status: "ready" });
  const [loadingThread, setLoadingThread] = useState(false);
  const [threadId, setThreadId] = useState<string>(uuidv4());
  const [error, setError] = useState<string | null>(null);
  const [todoItems, setTodoItems] = useState<TodoItem[]>([]);
  const [todoVisible, setTodoVisible] = useState(false);
  const [pendingQueue, setPendingQueue] = useState<string[]>([]);

  const activeThread = useRef(threadId);
  const approvalRef = useRef(approval);
  const historyRequest = useRef<AbortController | null>(null);
  const activeRun = useRef<ChatRun | null>(null);

  const assistantMsgRef = useRef<string>("");
  const toolCallsRef = useRef<ToolCallInfo[]>([]);
  const assistantIdRef = useRef<string>("");
  const pendingQueueRef = useRef<string[]>([]);

  const updateApproval = useCallback((next: ApprovalState) => {
    approvalRef.current = next;
    setApproval(next);
  }, []);

  const resetAssistantState = useCallback(() => {
    assistantMsgRef.current = "";
    toolCallsRef.current = [];
    assistantIdRef.current = uuidv4();
    setReviewing(false);
  }, []);

  const updateAssistantMessage = useCallback(() => {
    const updated: ChatMessage = {
      id: assistantIdRef.current,
      role: "assistant",
      content: assistantMsgRef.current,
      toolCalls: [...toolCallsRef.current],
      timestamp: Date.now(),
    };
    setMessages((prev) => {
      if (prev[prev.length - 1]?.id === updated.id) {
        return [...prev.slice(0, -1), updated];
      }
      return [...prev, updated];
    });
  }, []);

  const handleEvent = useCallback(
    (event: SSEEvent) => {
      switch (event.type) {
        case "error":
          if (activeRun.current) activeRun.current.failed = true;
          setError(event.message);
          setThinking(false);
          setReviewing(false);
          break;
        case "token":
          setReviewing(false);
          assistantMsgRef.current += event.content;
          updateAssistantMessage();
          break;

        case "tool_start": {
          if (toolCallsRef.current.some((toolCall) => toolCall.id === event.id)) break;
          const tc: ToolCallInfo = {
            id: event.id,
            name: event.name,
            args: "",
            status: "running",
          };
          toolCallsRef.current = [...toolCallsRef.current, tc];
          updateAssistantMessage();
          break;
        }

        case "tool_args": {
          toolCallsRef.current = toolCallsRef.current.map((tc) =>
            tc.id === event.id
              ? { ...tc, args: event.replace ? event.args : tc.args + event.args }
              : tc
          );
          updateAssistantMessage();
          break;
        }

        case "tool_result": {
          toolCallsRef.current = toolCallsRef.current.map((tc) =>
            tc.id === event.id
              ? { ...tc, result: event.content, status: event.status ?? "done" }
              : tc
          );
          updateAssistantMessage();
          break;
        }

        case "tool_end": {
          toolCallsRef.current = toolCallsRef.current.map((tc) =>
            tc.id === event.id && tc.status === "running" ? { ...tc, status: "done" as const } : tc
          );
          updateAssistantMessage();
          break;
        }

        case "interrupt":
          if (activeRun.current) activeRun.current.receivedInterrupt = Boolean(event.interrupt_id);
          updateApproval({ status: "pending", data: event.interrupt_id ? event : null });
          break;

        case "history_updated":
          onHistoryUpdated?.();
          break;

        case "thinking":
          if (event.status === "start") {
            setThinking(true);
          } else {
            // 延迟结束 thinking，保证动画至少显示 800ms
            const run = activeRun.current;
            setTimeout(() => { if (activeRun.current === run) setThinking(false); }, 800);
          }
          break;

        case "phase":
          if (event.phase === "reviewing") setReviewing(true);
          break;

        case "todo_update": {
          // 新格式：后端直接发送 todos 数组
          if (event.todos && Array.isArray(event.todos)) {
            const items: TodoItem[] = event.todos.map((t) => ({
              id: t.id || `todo-${Math.random().toString(36).slice(2)}`,
              content: t.content || "",
              status: todoStatus(t.status),
            }));
            setTodoItems(items);
            setTodoVisible(true);
          } else if (event.status_change === "executing") {
            // 执行阶段：将所有 pending 改为 in_progress
            setTodoItems((prev) =>
              prev.map((item) =>
                item.status === "pending" ? { ...item, status: "in_progress" as const } : item
              )
            );
          } else if (event.args) {
            // 兼容旧格式
            try {
              const args = JSON.parse(event.args);
              if (args.todos && Array.isArray(args.todos)) {
                const items: TodoItem[] = args.todos.map((t: Record<string, unknown>, i: number) => ({
                  id: (t.id as string) || `todo-${i}`,
                  content: (t.content as string) || "",
                  status: todoStatus(t.status),
                }));
                setTodoItems(items);
                setTodoVisible(true);
              }
            } catch {
              // 解析失败静默处理
            }
          }
          break;
        }

        case "done":
          if (activeRun.current) {
            activeRun.current.done = true;
            activeRun.current.failed ||= Boolean(event.failed);
            activeRun.current.interrupted = event.interrupted;
          }
          break;
      }
    },
    [onHistoryUpdated, updateApproval, updateAssistantMessage]
  );

  const { start, abort } = useSSE(handleEvent);

  const checkApproval = useCallback(async (id: string, allowMissing = false) => {
    const request = new AbortController();
    historyRequest.current = request;
    updateApproval({ status: "checking" });
    const state = await readApproval(id, request.signal, allowMissing);
    if (request.signal.aborted) return;
    if (state.status === "pending") {
      const history = await getMessages(id, request.signal).catch(() => []);
      if (request.signal.aborted) return;
      if (history.length) setMessages(historyMessages(history));
      if (state.data) setError(null);
    }
    historyRequest.current = null;
    updateApproval(state);
  }, [updateApproval]);

  const runStream = useCallback(async (request: StreamRequest, resuming = false) => {
    const id = activeThread.current;
    const run: ChatRun = { done: false, failed: false, interrupted: false, receivedInterrupt: false };
    activeRun.current = run;
    setError(null);
    setStreaming(true);

    try {
      if (!await start(request) || activeRun.current !== run) return false;
      if (!run.done && !run.failed) setError("连接提前结束，请重试。");
    } catch (error) {
      if (activeRun.current !== run) return false;
      run.failed = true;
      setError(error instanceof Error && !(error instanceof TypeError) ? error.message : "连接失败，请重试。");
    }

    const completed = run.done && !run.failed;
    if (completed && !run.interrupted) {
      updateApproval({ status: "ready" });
    } else if (!completed || (run.interrupted && !run.receivedInterrupt)) {
      await checkApproval(id, !resuming && !run.interrupted && !run.receivedInterrupt);
    }
    if (activeRun.current !== run) return false;

    activeRun.current = null;
    setStreaming(false);
    setThinking(false);
    setReviewing(false);
    return completed && approvalRef.current.status === "ready";
  }, [checkApproval, start, updateApproval]);

  const takeQueuedMessage = useCallback(() => {
    const next = pendingQueueRef.current.shift();
    if (next) setPendingQueue([...pendingQueueRef.current]);
    return next;
  }, []);

  const doSend = useCallback(async function sendNext(content: string) {
    if (approvalRef.current.status !== "ready" || activeRun.current) return;
    const id = activeThread.current;
    resetAssistantState();
    setThinking(false);
    setTodoItems([]);
    setTodoVisible(false);
    setMessages((previous) => [...previous, { id: uuidv4(), role: "user", content, timestamp: Date.now() }]);

    const proceed = await runStream((onChunk, signal) => streamChat(
      { message: content, thread_id: id, user_id: USER_ID, username: USERNAME }, onChunk, signal,
    ));
    if (proceed && activeThread.current === id) {
      const next = takeQueuedMessage();
      if (next) void sendNext(next);
    }
  }, [resetAssistantState, runStream, takeQueuedMessage]);

  const sendMessage = useCallback((content: string) => {
    const text = content.trim();
    if (!text || approvalRef.current.status !== "ready") return false;
    if (activeRun.current || pendingQueueRef.current.length > 0) {
      pendingQueueRef.current.push(text);
      setPendingQueue([...pendingQueueRef.current]);
      if (!activeRun.current) {
        const next = takeQueuedMessage();
        if (next) void doSend(next);
      }
    } else {
      void doSend(text);
    }
    return true;
  }, [doSend, takeQueuedMessage]);

  const resumeWith = useCallback(async (action: ResumeAction) => {
    const pending = approvalRef.current;
    if (activeRun.current || pending.status !== "pending" || !pending.data?.interrupt_id) return;
    const id = activeThread.current;
    const interruptId = pending.data.interrupt_id;
    const previous = messages[messages.length - 1];
    resetAssistantState();
    if (previous?.role === "assistant" && !previous.content && previous.toolCalls?.length) {
      assistantIdRef.current = previous.id;
      toolCallsRef.current = previous.toolCalls;
    }
    const proceed = await runStream((onChunk, signal) => resumeChat({
      thread_id: id,
      resume_data: { ...action, interrupt_id: interruptId },
    }, onChunk, signal), true);
    if (proceed && activeThread.current === id) {
      const next = takeQueuedMessage();
      if (next) void doSend(next);
    }
  }, [doSend, messages, resetAssistantState, runStream, takeQueuedMessage]);

  const resetThread = useCallback((id: string, nextApproval: ApprovalState) => {
    abort();
    historyRequest.current?.abort();
    historyRequest.current = null;
    activeRun.current = null;
    activeThread.current = id;
    setThreadId(id);
    setMessages([]);
    setStreaming(false);
    setThinking(false);
    updateApproval(nextApproval);
    setError(null);
    setTodoItems([]);
    setTodoVisible(false);
    pendingQueueRef.current = [];
    setPendingQueue([]);
    resetAssistantState();
  }, [abort, resetAssistantState, updateApproval]);

  const newChat = useCallback((expectedThreadId?: string) => {
    if (expectedThreadId !== undefined && expectedThreadId !== activeThread.current) return;
    resetThread(uuidv4(), { status: "ready" });
    setLoadingThread(false);
  }, [resetThread]);

  const loadThread = useCallback(async (id: string) => {
    if (id === activeThread.current && (activeRun.current || historyRequest.current)) return;
    resetThread(id, { status: "checking" });
    setLoadingThread(true);

    const request = new AbortController();
    historyRequest.current = request;
    const [history, state] = await Promise.allSettled([
      getMessages(id, request.signal),
      readApproval(id, request.signal),
    ]);
    if (request.signal.aborted) return;
    historyRequest.current = null;
    if (history.status === "fulfilled") {
      setMessages(historyMessages(history.value));
    } else {
      setError("无法读取此会话的历史消息，请重新打开会话。");
    }
    updateApproval(state.status === "fulfilled" ? state.value : { status: "unavailable" });
    setLoadingThread(false);
  }, [resetThread, updateApproval]);

  const retryApproval = useCallback(() => {
    if (!activeRun.current && !historyRequest.current) void checkApproval(activeThread.current);
  }, [checkApproval]);

  return {
    messages,
    streaming,
    thinking,
    reviewing,
    approvalStatus: approval.status,
    interruptData: approval.status === "pending" ? approval.data : null,
    loadingThread,
    threadId,
    error,
    todoItems,
    todoVisible,
    pendingQueue,
    sendMessage,
    resumeWith,
    newChat,
    loadThread,
    retryApproval,
  };
}
