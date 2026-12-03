"use client";

import { BookOpen, Bot, MessageSquare, Wrench } from "lucide-react";
import type { WorkspaceView } from "@/lib/types";

const VIEWS = [
  { id: "chat", label: "对话", icon: MessageSquare },
  { id: "skills", label: "Skills", icon: BookOpen },
  { id: "tools", label: "MCP 工具", icon: Wrench },
  { id: "subagents", label: "子 Agent", icon: Bot },
] as const;

interface Props {
  current: WorkspaceView;
  onSelect: (view: WorkspaceView) => void;
}

export default function WorkspaceNavigation({ current, onSelect }: Props) {
  return (
    <nav
      aria-label="主导航"
      className="flex shrink-0 gap-1 border-b border-gray-200 bg-slate-50 p-1.5 md:w-[84px] md:flex-col md:border-r md:border-b-0 md:px-2 md:py-4"
    >
      <div aria-label="智能采购助手" className="mx-auto mb-3 hidden h-10 w-10 items-center justify-center rounded-xl bg-primary text-base font-bold text-white md:flex">
        采
      </div>
      {VIEWS.map(({ id, label, icon: Icon }) => (
        <button
          key={id}
          type="button"
          aria-current={current === id ? "page" : undefined}
          onClick={() => onSelect(id)}
          className={`flex min-h-12 flex-1 flex-col items-center justify-center gap-1 rounded-lg text-xs focus-visible:outline-2 focus-visible:outline-blue-500 md:min-h-14 md:flex-none ${
            current === id ? "bg-blue-100 font-medium text-blue-700" : "text-slate-600 hover:bg-slate-200/60"
          }`}
        >
          <Icon size={17} aria-hidden="true" />
          <span>{label}</span>
        </button>
      ))}
    </nav>
  );
}
