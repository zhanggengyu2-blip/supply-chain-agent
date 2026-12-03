"use client";

import { useEffect, useRef, useState } from "react";
import { RefreshCw } from "lucide-react";
import { getCapabilities } from "@/lib/api";
import type { CapabilityCatalog, CapabilityView } from "@/lib/types";
import { SkillDetails, SubagentDetails, ToolDetails } from "./CapabilityDetails";
import { capabilityLabel } from "./labels";

const TITLES = { skills: "Skills", tools: "MCP 工具", subagents: "子 Agent" };
const ITEM_LABELS = { skills: "个技能", tools: "个工具", subagents: "个角色" };
const EMPTY_MESSAGES = { skills: "暂无技能", tools: "暂无 MCP 工具", subagents: "暂无子 Agent" };
const TOOL_GROUPS = [
  ["supplier_", "供应商"],
  ["part_", "零部件"],
  ["warehouse_", "仓库"],
  ["inventory_", "库存"],
  ["order_", "采购订单"],
] as const;

interface CatalogEntry {
  id: string;
  name: string;
}

interface CatalogGroup {
  label: string;
  entries: CatalogEntry[];
}

function catalogGroups(catalog: CapabilityCatalog, view: CapabilityView): CatalogGroup[] {
  if (view === "skills") {
    const skills = [...catalog.skills].sort((a, b) =>
      Number(b.name === "erpnext-read-procurement") - Number(a.name === "erpnext-read-procurement")
    );
    return [{ label: "", entries: skills }];
  }
  if (view === "subagents") {
    return [{ label: "", entries: catalog.subagents.map(({ name }) => ({ id: name, name })) }];
  }

  const groups = new Map<string, CatalogEntry[]>(TOOL_GROUPS.map(([, label]) => [label, []]));
  groups.set("其他", []);
  const readsFirst = [...catalog.tools].sort((a, b) =>
    Number(b.name === "supplier_page") - Number(a.name === "supplier_page") ||
    Number(a.access === "mock_write") - Number(b.access === "mock_write")
  );
  for (const { name } of readsFirst) {
    const label = TOOL_GROUPS.find(([prefix]) => name.startsWith(prefix))?.[1] ?? "其他";
    groups.get(label)?.push({ id: name, name });
  }
  return Array.from(groups, ([label, entries]) => ({ label, entries })).filter(({ entries }) => entries.length > 0);
}

interface Props {
  view: CapabilityView | null;
  onSelectView: (view: CapabilityView) => void;
}

export default function CapabilityBrowser({ view, onSelectView }: Props) {
  const [catalog, setCatalog] = useState<CapabilityCatalog | null>(null);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [refreshCount, setRefreshCount] = useState(0);
  const [selections, setSelections] = useState<Partial<Record<CapabilityView, string>>>({});
  const selectedRow = useRef<HTMLButtonElement>(null);
  const detailPane = useRef<HTMLElement>(null);
  const focusSelectedRow = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setFailed(false);
    getCapabilities(controller.signal, refreshCount > 0)
      .then((data) => { if (!controller.signal.aborted) setCatalog(data); })
      .catch(() => { if (!controller.signal.aborted) setFailed(true); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [refreshCount]);

  const groups = catalog && view ? catalogGroups(catalog, view) : [];
  const entries = groups.flatMap((group) => group.entries);
  const selectedId = view ? selections[view] : undefined;
  const selected = entries.find(({ id }) => id === selectedId) ?? entries[0];
  const activeId = selected?.id;

  useEffect(() => {
    detailPane.current?.scrollTo({ top: 0 });
    selectedRow.current?.scrollIntoView({ block: "nearest" });
    if (focusSelectedRow.current) {
      selectedRow.current?.focus({ preventScroll: true });
      focusSelectedRow.current = false;
    }
  }, [view, activeId]);

  if (!view) return null;

  const availableTools = new Set(catalog?.tools.map(({ name }) => name));
  const skill = view === "skills" ? catalog?.skills.find(({ id }) => id === activeId) : undefined;
  const tool = view === "tools" ? catalog?.tools.find(({ name }) => name === activeId) : undefined;
  const subagent = view === "subagents" ? catalog?.subagents.find(({ name }) => name === activeId) : undefined;
  const mcpUnavailable = view === "tools" && catalog?.tools_available === false;
  const emptyMessage = !catalog && loading ? "正在读取能力目录…"
    : !catalog && failed ? "无法读取能力目录，请重试。"
    : mcpUnavailable ? "MCP 服务暂不可用，请重试。"
    : EMPTY_MESSAGES[view];

  function openTool(name: string) {
    focusSelectedRow.current = true;
    setSelections((current) => ({ ...current, tools: name }));
    onSelectView("tools");
  }

  return (
    <div className="flex min-h-0 min-w-0 flex-1 flex-col md:flex-row">
      <aside aria-label={`${TITLES[view]}列表`} className="flex max-h-[36dvh] min-h-0 shrink-0 flex-col border-b border-gray-200 bg-sidebar md:max-h-none md:w-[260px] md:border-r md:border-b-0 lg:w-[280px]">
        <header className="flex min-h-14 items-center justify-between gap-2 px-4 py-3 md:min-h-[76px] md:py-4">
          <div>
            <h2 className="text-base font-semibold text-gray-900">{TITLES[view]}</h2>
            {catalog && !mcpUnavailable && (
              <p className="mt-1 text-xs text-gray-500">{entries.length} {ITEM_LABELS[view]}</p>
            )}
          </div>
          <button
            type="button"
            aria-label="刷新能力目录"
            title="刷新能力目录"
            disabled={loading}
            onClick={() => setRefreshCount((count) => count + 1)}
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-gray-600 hover:bg-gray-200/70 focus-visible:outline-2 focus-visible:outline-blue-500 disabled:text-gray-400"
          >
            <RefreshCw size={16} aria-hidden="true" className={loading ? "motion-safe:animate-spin" : undefined} />
          </button>
        </header>
        {failed && catalog && <p role="alert" className="px-4 pb-3 text-xs text-red-700">刷新失败，正在显示上次读取的目录。</p>}
        <div className="min-h-0 overflow-y-auto px-2 pb-2 md:flex-1">
          {groups.map(({ label, entries }) => (
            <div key={label} className="mb-2 last:mb-0">
              {label && <h3 className="px-2 pb-1 pt-2 text-xs font-medium text-gray-500">{label}</h3>}
              <ul className="space-y-0.5">
                {entries.map(({ id, name }) => {
                  const title = capabilityLabel(view, name);
                  const active = id === activeId;
                  return (
                    <li key={id}>
                      <button
                        ref={active ? selectedRow : undefined}
                        type="button"
                        aria-current={active ? "true" : undefined}
                        onClick={() => setSelections((current) => ({ ...current, [view]: id }))}
                        className={`block min-h-11 w-full rounded-lg px-2.5 py-2 text-left text-sm focus-visible:outline-2 focus-visible:outline-inset focus-visible:outline-blue-500 ${
                          active ? "bg-blue-50 font-medium text-blue-700" : "text-gray-700 hover:bg-gray-100"
                        }`}
                      >
                        <span className="block [overflow-wrap:anywhere]">{title}</span>
                        {title !== name && <code className="mt-0.5 block text-[11px] font-normal text-gray-500 [overflow-wrap:anywhere]">{name}</code>}
                      </button>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </div>
      </aside>
      <section ref={detailPane} aria-label="能力详情" className="min-h-0 min-w-0 flex-1 overflow-y-auto bg-white px-4 py-5 md:px-8 md:py-7 lg:px-10">
        <div className="mx-auto max-w-4xl">
          {skill && <SkillDetails skill={skill} availableTools={availableTools} onOpenTool={openTool} />}
          {tool && <ToolDetails tool={tool} />}
          {subagent && <SubagentDetails subagent={subagent} availableTools={availableTools} onOpenTool={openTool} />}
          {!selected && (
            <div className="flex min-h-40 flex-col items-center justify-center gap-2 text-center text-sm text-gray-500">
              <p role={!catalog && failed ? "alert" : "status"}>{emptyMessage}</p>
              {(failed || mcpUnavailable) && !loading && (
                <button type="button" onClick={() => setRefreshCount((count) => count + 1)} className="min-h-9 rounded-lg px-3 text-blue-700 hover:bg-blue-50 focus-visible:outline-2 focus-visible:outline-blue-500">重新读取</button>
              )}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
