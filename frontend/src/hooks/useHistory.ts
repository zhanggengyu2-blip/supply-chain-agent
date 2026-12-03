"use client";

import { useState, useCallback, useEffect, useRef } from "react";
import { Conversation, ConversationUpdate } from "@/lib/types";
import { getConversations, deleteConversation, updateConversation } from "@/lib/api";

export function useHistory() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [loading, setLoading] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const latestRefresh = useRef(0);

  const refresh = useCallback(async () => {
    const request = ++latestRefresh.current;
    setLoading(true);
    try {
      const data = await getConversations();
      if (request === latestRefresh.current) setConversations(data);
    } catch {
      // 静默失败
    } finally {
      if (request === latestRefresh.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
    // 窗口获得焦点时自动刷新（解决后端重启后历史不显示问题）
    const onFocus = () => refresh();
    window.addEventListener("focus", onFocus);
    // 首次加载失败时 3s 后重试
    const retry = setTimeout(() => refresh(), 3000);
    return () => {
      window.removeEventListener("focus", onFocus);
      clearTimeout(retry);
    };
  }, [refresh]);

  const remove = useCallback(
    async (threadId: string) => {
      await deleteConversation(threadId);
      setConversations((prev) => prev.filter((c) => c.thread_id !== threadId));
      void refresh();
    },
    [refresh]
  );

  const update = useCallback(
    async (threadId: string, changes: ConversationUpdate) => {
      const updated = await updateConversation(threadId, changes);
      setConversations((prev) => prev
        .map((conversation) => conversation.thread_id === threadId ? updated : conversation)
        .sort((a, b) =>
          Number(Boolean(b.pinned)) - Number(Boolean(a.pinned)) ||
          Date.parse(b.updated_at) - Date.parse(a.updated_at)
        ));
      void refresh();
    },
    [refresh]
  );

  const filtered = searchQuery.trim()
    ? conversations.filter((c) =>
        c.title.toLowerCase().includes(searchQuery.toLowerCase())
      )
    : conversations;

  return {
    conversations: filtered,
    loading,
    searchQuery,
    setSearchQuery,
    refresh,
    remove,
    update,
  };
}
