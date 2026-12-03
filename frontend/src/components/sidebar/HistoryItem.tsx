"use client";

import { useId, useRef, useState, type FormEvent } from "react";
import { Ellipsis, MessageSquare, Pencil, Pin, PinOff, Trash2 } from "lucide-react";
import { Conversation, ConversationUpdate } from "@/lib/types";

interface Props {
  conversation: Conversation;
  active: boolean;
  onSelect: (id: string) => void;
  onDelete: (id: string) => Promise<void>;
  onUpdate: (id: string, changes: ConversationUpdate) => Promise<void>;
}

const MENU_ITEM = "flex w-full items-center gap-2 rounded-md px-3 py-2 text-left text-sm hover:bg-gray-50";

export default function HistoryItem({
  conversation,
  active,
  onSelect,
  onDelete,
  onUpdate,
}: Props) {
  const id = useId();
  const menu = useRef<HTMLDivElement>(null);
  const menuButton = useRef<HTMLButtonElement>(null);
  const renameDialog = useRef<HTMLDialogElement>(null);
  const titleInput = useRef<HTMLInputElement>(null);
  const [pending, setPending] = useState(false);
  const [rowError, setRowError] = useState<string | null>(null);
  const [renameError, setRenameError] = useState<string | null>(null);
  const { thread_id: threadId, title, pinned } = conversation;

  async function runRowAction(action: () => Promise<void>, failureMessage: string) {
    menu.current?.hidePopover();
    setRowError(null);
    setPending(true);
    try {
      await action();
    } catch {
      setRowError(failureMessage);
    } finally {
      setPending(false);
    }
  }

  function openRename() {
    menu.current?.hidePopover();
    setRowError(null);
    setRenameError(null);
    if (titleInput.current) titleInput.current.value = title;
    renameDialog.current?.showModal();
    titleInput.current?.select();
  }

  async function saveTitle(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextTitle = titleInput.current?.value.trim() ?? "";
    if (!nextTitle || [...nextTitle].length > 80) {
      setRenameError("请输入 1 至 80 个字符的会话标题。");
      return;
    }
    setRenameError(null);
    setPending(true);
    try {
      await onUpdate(threadId, { title: nextTitle });
      renameDialog.current?.close();
    } catch {
      setRenameError("重命名失败，请重试。");
    } finally {
      setPending(false);
    }
  }

  const pinLabel = pinned ? "取消置顶" : "置顶";
  return (
    <div className="mx-2">
      <div className={`flex items-center rounded-lg transition-colors ${
        active ? "bg-blue-50 text-blue-700" : "text-gray-700 hover:bg-gray-100"
      }`}>
        <button
          type="button"
          aria-current={active ? "true" : undefined}
          onClick={() => onSelect(threadId)}
          className="flex min-w-0 flex-1 items-center gap-2 rounded-lg py-2.5 pl-3 text-left text-sm"
          title={title}
        >
          {pinned ? <Pin size={14} aria-label="已置顶" className="shrink-0 text-blue-600" /> : (
            <MessageSquare size={14} aria-hidden="true" className="shrink-0 opacity-60" />
          )}
          <span className="truncate">{title}</span>
        </button>
        <button
          ref={menuButton}
          type="button"
          popoverTarget={`${id}-actions`}
          aria-label={`会话操作：${title}`}
          disabled={pending}
          className="mr-1.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-md text-gray-500 hover:bg-gray-200/70 hover:text-gray-700 disabled:opacity-50"
        >
          <Ellipsis size={16} aria-hidden="true" />
        </button>
      </div>

      <div
        ref={menu}
        id={`${id}-actions`}
        popover="auto"
        className="fixed inset-auto m-0 w-32 rounded-lg border border-gray-200 bg-white p-1 text-gray-700 shadow-lg [position-area:block-end_span-inline-start] [position-try-fallbacks:flip-block]"
      >
        <button
          type="button"
          className={MENU_ITEM}
          onClick={() => runRowAction(() => onUpdate(threadId, { pinned: !pinned }), `${pinLabel}失败，请重试。`)}
        >
          {pinned ? <PinOff size={14} aria-hidden="true" /> : <Pin size={14} aria-hidden="true" />}
          {pinLabel}
        </button>
        <button type="button" className={MENU_ITEM} onClick={openRename}>
          <Pencil size={14} aria-hidden="true" />重命名
        </button>
        <button
          type="button"
          className={`${MENU_ITEM} text-red-600 hover:bg-red-50`}
          onClick={() => runRowAction(() => onDelete(threadId), "删除失败，请重试。")}
        >
          <Trash2 size={14} aria-hidden="true" />删除
        </button>
      </div>
      {rowError && <p role="alert" className="px-3 pb-2 text-xs text-red-600">{rowError}</p>}

      <dialog
        ref={renameDialog}
        aria-labelledby={`${id}-rename`}
        onCancel={(event) => { if (pending) event.preventDefault(); }}
        onClose={() => menuButton.current?.focus()}
        className="fixed inset-0 m-auto w-[calc(100%-2rem)] max-w-sm rounded-2xl border border-gray-200 bg-white p-5 text-gray-800 shadow-xl backdrop:bg-gray-900/30"
      >
        <form onSubmit={saveTitle}>
          <h2 id={`${id}-rename`} className="text-base font-semibold">重命名会话</h2>
          <label htmlFor={`${id}-title`} className="mt-4 block text-sm text-gray-600">会话标题</label>
          <input
            ref={titleInput}
            id={`${id}-title`}
            type="text"
            defaultValue={title}
            readOnly={pending}
            aria-invalid={renameError ? true : undefined}
            className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
          />
          {renameError && <p role="alert" className="mt-2 text-xs text-red-600">{renameError}</p>}
          <div className="mt-4 flex justify-end gap-2 text-sm">
            <button
              type="button"
              disabled={pending}
              onClick={() => renameDialog.current?.close()}
              className="rounded-lg px-3 py-2 text-gray-600 hover:bg-gray-100 disabled:opacity-50"
            >
              取消
            </button>
            <button
              type="submit"
              disabled={pending}
              className="rounded-lg bg-blue-600 px-3 py-2 text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {pending ? "保存中" : "保存"}
            </button>
          </div>
        </form>
      </dialog>
    </div>
  );
}
