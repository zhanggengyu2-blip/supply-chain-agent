"use client";

import { ChatMessage, InterruptData, TodoItem } from "@/lib/types";
import MessageList from "./MessageList";
import WelcomeScreen from "./WelcomeScreen";
import InputBar from "./InputBar";
import ThinkingIndicator from "./ThinkingIndicator";
import TodoListPanel from "./TodoListPanel";
import InterruptBanner from "@/components/interrupt/InterruptBanner";

interface Props {
  error?: string | null;
  threadId: string;
  messages: ChatMessage[];
  streaming: boolean;
  thinking: boolean;
  reviewing: boolean;
  loadingThread: boolean;
  approvalStatus: "ready" | "checking" | "unavailable" | "pending";
  interruptData: InterruptData | null;
  todoItems: TodoItem[];
  todoVisible: boolean;
  pendingQueue: string[];
  onSend: (msg: string) => boolean;
  onSupplement: (text: string) => void;
  onApprove: () => void;
  onReject: () => void;
  onRetryApproval: () => void;
}

export default function ChatArea({
  error,
  threadId,
  messages,
  streaming,
  thinking,
  reviewing,
  loadingThread,
  approvalStatus,
  interruptData,
  todoItems,
  todoVisible,
  pendingQueue,
  onSend,
  onSupplement,
  onApprove,
  onReject,
  onRetryApproval,
}: Props) {
  const hasMessages = messages.length > 0;
  const inputBlocked = loadingThread ? "正在读取对话…"
    : approvalStatus === "checking" ? "正在核对审批状态…"
    : approvalStatus === "unavailable" ? "重新读取审批状态后可继续发送"
    : approvalStatus === "pending" ? "请先处理待确认操作" : undefined;
  const pendingDetailsMissing = approvalStatus === "pending" && !interruptData;

  return (
    <main className="flex min-h-0 min-w-0 flex-1 flex-col bg-gray-50/50">
      {/* TODO 任务列表 - 最顶层悬浮（在 main 层级，不被任何父级影响） */}
      <TodoListPanel items={todoItems} visible={todoVisible} />

      {/* 消息区域 / 欢迎页 */}
      {loadingThread ? (
        <div role="status" className="flex flex-1 items-center justify-center px-6 text-sm text-gray-500">正在读取对话…</div>
      ) : hasMessages ? (
        <MessageList key={threadId} messages={messages} streaming={streaming} />
      ) : (
        <WelcomeScreen onPromptClick={onSend} />
      )}

      {/* 深度思考动画 */}
      {(thinking || reviewing) && <ThinkingIndicator visible message={reviewing ? "正在核对结果" : undefined} />}

      {/* 中断交互区 */}
      {error && <div role="alert" className="mx-6 mb-3 rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</div>}
      {!loadingThread && approvalStatus === "checking" && (
        <p role="status" className="mx-6 mb-3 text-sm text-gray-600">正在核对审批状态…</p>
      )}
      {(approvalStatus === "unavailable" || pendingDetailsMissing) && (
        <div className="mx-6 mb-3 flex flex-wrap items-center gap-3 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">
          <p role="alert">{pendingDetailsMissing ? "此会话仍有待处理操作，审批详情暂不可读取。" : "审批状态读取失败。"}</p>
          <button type="button" disabled={streaming} onClick={onRetryApproval} className="rounded px-2 py-1 font-medium underline disabled:opacity-50">重新读取审批状态</button>
        </div>
      )}
      {!loadingThread && approvalStatus === "pending" && interruptData && (
        <InterruptBanner
          key={interruptData.interrupt_id ?? `${threadId}-${interruptData.interrupt_type}`}
          data={interruptData}
          disabled={streaming}
          onSupplement={onSupplement}
          onApprove={onApprove}
          onReject={onReject}
        />
      )}

      {/* 输入区 */}
      <InputBar onSend={onSend} blockedReason={inputBlocked} streaming={streaming} queued={pendingQueue.length} />
    </main>
  );
}
