import { CapabilityCatalog, Conversation, ConversationUpdate, ChatRequest, ChatState, ResumeRequest } from "./types";

const BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";
const USER_ID = "user-001";

// ===== 对话 API =====
export async function streamChat(
  request: ChatRequest,
  onChunk: (chunk: string) => void,
  signal?: AbortSignal
): Promise<void> {
  const response = await fetch(`${BASE_URL}/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
    signal,
  });

  if (!response.ok) {
    const detail = await response.json().catch(() => ({}));
    throw new Error(detail.detail || `请求失败: ${response.status}`);
  }

  const reader = response.body?.getReader();
  if (!reader) throw new Error("No response body");

  const decoder = new TextDecoder();
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    onChunk(decoder.decode(value, { stream: true }));
  }
}

export async function resumeChat(
  request: ResumeRequest,
  onChunk: (chunk: string) => void,
  signal?: AbortSignal
): Promise<void> {
  const response = await fetch(
    `${BASE_URL}/chat/${encodeURIComponent(request.thread_id)}/resume?user_id=${USER_ID}`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ resume_data: request.resume_data }),
      signal,
    }
  );

  if (!response.ok) {
    const detail = await response.json().catch(() => ({}));
    throw new Error(typeof detail.detail === "string" ? detail.detail : `恢复失败（${response.status}）`);
  }

  const reader = response.body?.getReader();
  if (!reader) throw new Error("No response body");

  const decoder = new TextDecoder();
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    onChunk(decoder.decode(value, { stream: true }));
  }
}

export async function getChatState(threadId: string, signal?: AbortSignal): Promise<ChatState | null> {
  const res = await fetch(`${BASE_URL}/chat/${encodeURIComponent(threadId)}/state?user_id=${USER_ID}`, { signal, cache: "no-store" });
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`State failed: ${res.status}`);
  return res.json();
}

// ===== 历史 API =====

export async function getConversations(): Promise<Conversation[]> {
  const res = await fetch(`${BASE_URL}/history?user_id=${USER_ID}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`History failed: ${res.status}`);
  const data = await res.json();
  return data.conversations ?? [];
}

export async function getMessages(threadId: string, signal?: AbortSignal): Promise<Record<string, unknown>[]> {
  const res = await fetch(`${BASE_URL}/history/${encodeURIComponent(threadId)}/messages`, { signal, cache: "no-store" });
  if (!res.ok) throw new Error(`Messages failed: ${res.status}`);
  const data = await res.json();
  return Array.isArray(data) ? data : data.messages ?? [];
}

export async function updateConversation(
  threadId: string,
  changes: ConversationUpdate
): Promise<Conversation> {
  const res = await fetch(`${BASE_URL}/history/${encodeURIComponent(threadId)}?user_id=${USER_ID}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(changes),
  });
  if (!res.ok) throw new Error(`History update failed: ${res.status}`);
  return res.json();
}

export async function deleteConversation(threadId: string): Promise<void> {
  const res = await fetch(`${BASE_URL}/history/${threadId}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error(`Delete failed: ${res.status}`);
}

export async function getCapabilities(signal: AbortSignal, refresh = false): Promise<CapabilityCatalog> {
  const query = refresh ? "?refresh=true" : "";
  const response = await fetch(`${BASE_URL}/capabilities${query}`, { signal, cache: "no-store" });
  if (!response.ok) throw new Error(`Capabilities failed: ${response.status}`);
  return response.json();
}
