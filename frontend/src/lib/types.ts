// ===== SSE 事件类型 =====
export interface SSETokenEvent {
  type: "token";
  content: string;
  source: "main" | "analyst" | "order";
}

export interface SSEToolStartEvent {
  type: "tool_start";
  name: string;
  id: string;
}

export interface SSEToolArgsEvent {
  type: "tool_args";
  id: string;
  args: string;
  replace?: boolean;
}

export interface SSEToolResultEvent {
  type: "tool_result";
  id: string;
  name: string;
  content: string;
  status?: "done" | "error";
}

export interface SSEToolEndEvent {
  type: "tool_end";
  id: string;
}

export interface SSEInterruptEvent extends InterruptData {
  type: "interrupt";
}

export interface SSEDoneEvent {
  type: "done";
  failed?: boolean;
  thread_id: string;
  interrupted: boolean;
}

export interface SSEThinkingEvent {
  type: "thinking";
  status: "start" | "end";
}

export interface SSETodoUpdateEvent {
  type: "todo_update";
  phase?: string;
  todos?: { id: string; content: string; status: string }[];
  status_change?: string;
  // 旧版字段
  tool?: string;
  args?: string;
  result?: string;
}

export interface SSEPhaseEvent {
  type: "phase";
  phase: "thinking" | "planning" | "executing" | "reviewing" | "done";
  label: string;
}

export interface SSEErrorEvent { type: "error"; message: string; }

export type SSEEvent =
  | SSEErrorEvent
  | SSETokenEvent
  | SSEToolStartEvent
  | SSEToolArgsEvent
  | SSEToolResultEvent
  | SSEToolEndEvent
  | SSEInterruptEvent
  | { type: "history_updated"; thread_id: string }
  | SSEDoneEvent
  | SSEThinkingEvent
  | SSETodoUpdateEvent
  | SSEPhaseEvent;

// ===== 中断数据 =====
export interface InterruptData {
  interrupt_type: string;
  interrupt_id?: string;
  // order_info_supplement：订单信息补充
  extracted_data?: Record<string, unknown>;
  missing_fields?: string[];
  message?: string;
  // hitl_approval：人工审批
  order_data?: Record<string, unknown> | Record<string, unknown>[];
  tool_name?: string;
  tool_args?: Record<string, unknown> | Record<string, unknown>[];
}

export interface ChatState {
  thread_id: string;
  interrupted: boolean;
  interrupt_data?: InterruptData | null;
}

// ===== 消息类型 =====
export interface ToolCallInfo {
  id: string;
  name: string;
  args: string;
  result?: string;
  status: "running" | "done" | "error";
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  source?: string;
  toolCalls?: ToolCallInfo[];
  timestamp: number;
}

// ===== TODO 任务列表 =====
export interface TodoItem {
  id: string;
  content: string;
  status: "pending" | "in_progress" | "completed" | "cancelled";
}

export interface TodoState {
  items: TodoItem[];
  visible: boolean;
}

// ===== 会话历史 =====
export interface Conversation {
  thread_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  pinned?: boolean;
}

export type ConversationUpdate = Partial<Pick<Conversation, "title" | "pinned">>;

// ===== 能力目录 =====
export type CapabilityView = "skills" | "tools" | "subagents";
export type WorkspaceView = "chat" | CapabilityView;

export interface CatalogSkill {
  id: string;
  name: string;
  description: string;
  source: "builtin";
  content: string;
  tool_names: string[];
}

export interface CatalogTool {
  name: string;
  description: string;
  access: "read" | "mock_write";
  input_schema: Record<string, unknown>;
}

export interface CatalogSubagent {
  name: string;
  description: string;
  source: "config" | "framework";
  tool_names: string[];
}

export interface CapabilityCatalog {
  skills: CatalogSkill[];
  tools: CatalogTool[];
  subagents: CatalogSubagent[];
  tools_available: boolean;
}

// ===== 请求/响应 =====
export interface ChatRequest {
  message: string;
  thread_id: string;
  user_id: string;
  username: string;
}

export type ResumeAction = { supplement: string } | { decisions: { type: "approve" | "reject" }[] };

export interface ResumeRequest {
  thread_id: string;
  resume_data: ResumeAction & { interrupt_id?: string };
}

// ===== 功能卡片 =====
export interface CapabilityCard {
  icon: string;
  title: string;
  description: string;
  prompt: string;
}
