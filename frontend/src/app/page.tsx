"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import CapabilityBrowser from "@/components/capabilities/CapabilityBrowser";
import Sidebar from "@/components/sidebar/Sidebar";
import WorkspaceNavigation from "@/components/sidebar/WorkspaceNavigation";
import ChatArea from "@/components/chat/ChatArea";
import { useChat } from "@/hooks/useChat";
import { useHistory } from "@/hooks/useHistory";
import { WorkspaceView } from "@/lib/types";

export default function Home() {
  const [view, setView] = useState<WorkspaceView>("chat");
  const [visitedCapabilities, setVisitedCapabilities] = useState(false);
  const history = useHistory();
  const chat = useChat(history.refresh);
  const wasStreaming = useRef(false);

  // 聊天结束后自动刷新历史列表
  useEffect(() => {
    const completed = wasStreaming.current && !chat.streaming;
    wasStreaming.current = chat.streaming;
    if (completed) {
      // 延迟 500ms 等待后端保存完成
      const timer = setTimeout(() => history.refresh(), 500);
      return () => clearTimeout(timer);
    }
  }, [chat.streaming, history.refresh]);

  const handleDeleteThread = useCallback(
    async (threadId: string) => {
      await history.remove(threadId);
      chat.newChat(threadId);
    },
    [history, chat]
  );

  const handleSupplement = useCallback(
    (text: string) => {
      chat.resumeWith({ supplement: text });
    },
    [chat]
  );

  const handleApprove = useCallback(() => {
    chat.resumeWith({ decisions: Array.from({ length: Array.isArray(chat.interruptData?.order_data) ? chat.interruptData.order_data.length : 1 }, () => ({ type: "approve" })) });
  }, [chat]);

  const handleReject = useCallback(() => {
    chat.resumeWith({ decisions: Array.from({ length: Array.isArray(chat.interruptData?.order_data) ? chat.interruptData.order_data.length : 1 }, () => ({ type: "reject" })) });
  }, [chat]);

  function selectView(nextView: WorkspaceView) {
    setView(nextView);
    if (nextView !== "chat") setVisitedCapabilities(true);
  }

  const chatting = view === "chat";

  return (
    <div className="flex h-dvh flex-col overflow-hidden md:flex-row">
      <WorkspaceNavigation current={view} onSelect={selectView} />
      <div className="relative flex min-h-0 min-w-0 flex-1">
        <div inert={!chatting} className={`absolute inset-0 flex min-h-0 min-w-0 ${chatting ? "visible" : "invisible"}`}>
          <Sidebar
            conversations={history.conversations}
            activeThreadId={chat.threadId}
            searchQuery={history.searchQuery}
            onSearchChange={history.setSearchQuery}
            onNewChat={() => chat.newChat()}
            onSelectThread={chat.loadThread}
            onDeleteThread={handleDeleteThread}
            onUpdateThread={history.update}
          />
          <ChatArea
            error={chat.error}
            threadId={chat.threadId}
            messages={chat.messages}
            streaming={chat.streaming}
            thinking={chat.thinking}
            reviewing={chat.reviewing}
            loadingThread={chat.loadingThread}
            approvalStatus={chat.approvalStatus}
            interruptData={chat.interruptData}
            todoItems={chat.todoItems}
            todoVisible={chat.todoVisible}
            pendingQueue={chat.pendingQueue}
            onSend={chat.sendMessage}
            onSupplement={handleSupplement}
            onApprove={handleApprove}
            onReject={handleReject}
            onRetryApproval={chat.retryApproval}
          />
        </div>
        {visitedCapabilities && <CapabilityBrowser view={chatting ? null : view} onSelectView={selectView} />}
      </div>
    </div>
  );
}
