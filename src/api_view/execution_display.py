"""把执行流投影为用户可见的答复和逐次工具记录。"""

import json
from dataclasses import dataclass


def message_text(message) -> str:
    text = getattr(message, "text", None)
    if isinstance(text, str):
        return text
    content = getattr(message, "content", "")
    return content if isinstance(content, str) else ""


def _plain_assistant(message) -> bool:
    return (
        getattr(message, "type", "") in {"ai", "AIMessageChunk"}
        and not getattr(message, "tool_calls", None)
        and not getattr(message, "tool_call_chunks", None)
        and not getattr(message, "additional_kwargs", {}).get("lc_source")
    )


class FinalReply:
    def __init__(self, input_id: str | None):
        self.input_id = input_id
        self.root_messages = None
        self.observed_ids: set[str] = set()
        self.last_output_id = None
        self.last_output = ""

    def observe_model(self, message):
        message_id = getattr(message, "id", None)
        if message_id != self.last_output_id or not _plain_assistant(message):
            self.last_output = ""
        self.last_output_id = message_id
        if _plain_assistant(message):
            if message_id:
                self.observed_ids.add(message_id)
            text = message_text(message)
            if getattr(message, "type", "") == "ai":
                self.last_output = text
            else:
                self.last_output += text

    def finish(self) -> str:
        # 主图的最终状态包含通过评审后的答复，子图和评审产生的信息不会成为正文。
        if self.root_messages is None:
            return self.last_output
        if not self.root_messages:
            return ""
        final_message = self.root_messages[-1]
        if not _plain_assistant(final_message):
            return ""
        current_turn = self.input_id is not None and any(
            getattr(message, "id", None) == self.input_id for message in self.root_messages
        )
        if current_turn or getattr(final_message, "id", None) in self.observed_ids:
            return message_text(final_message)
        return ""


@dataclass
class _ToolSlot:
    id: str = ""
    name: str = ""
    pending_args: str = ""


class ToolTrace:
    def __init__(self):
        self.rows: list[dict] = []
        self.by_id: dict[str, dict] = {}
        self._slots: dict[tuple, _ToolSlot] = {}

    def restore(self, rows):
        for saved in rows:
            row = dict(saved)
            self.by_id[row["id"]] = row
            self.rows.append(row)

    def _start(self, call_id, name):
        row = {"id": call_id, "name": name, "args": "", "status": "running"}
        self.by_id[call_id] = row
        self.rows.append(row)
        return "tool_start", {"id": call_id, "name": name}

    def record_calls(self, message, namespace, metadata):
        fragments = getattr(message, "tool_call_chunks", None)
        if not fragments:
            # 部分模型只提供完整消息。已收集的片段以完整参数校准。
            for call in getattr(message, "tool_calls", None) or []:
                call_id, name = call.get("id"), call.get("name")
                if not call_id or not name:
                    continue
                if call_id not in self.by_id:
                    yield self._start(call_id, name)
                row = self.by_id[call_id]
                args = call.get("args", {})
                try:
                    if row["args"] and json.loads(row["args"]) == args:
                        continue
                except ValueError:
                    pass
                row["args"] = json.dumps(args, ensure_ascii=False)
                yield "tool_args", {"id": call_id, "args": row["args"], "replace": True}
            return

        for fragment in fragments:
            key = (tuple(namespace or ()), metadata.get("langgraph_checkpoint_ns"),
                   getattr(message, "id", None), fragment.get("index"))
            slot = self._slots.setdefault(key, _ToolSlot())
            call_id = fragment.get("id")
            if call_id:
                if slot.id and slot.id != call_id:
                    slot = self._slots[key] = _ToolSlot()
                slot.id = call_id
            if fragment.get("name"):
                slot.name = fragment["name"]
            slot.pending_args += fragment.get("args") or ""
            if not slot.id or not slot.name:
                continue
            if slot.id not in self.by_id:
                yield self._start(slot.id, slot.name)
            if slot.pending_args:
                self.by_id[slot.id]["args"] += slot.pending_args
                yield "tool_args", {"id": slot.id, "args": slot.pending_args}
                slot.pending_args = ""

    def record_result(self, message):
        call_id = getattr(message, "tool_call_id", "")
        name = getattr(message, "name", None)
        if not call_id or (call_id not in self.by_id and not name):
            return
        if call_id not in self.by_id:
            # 恢复审批时，结果可能来自上一段已经发起的工具调用。
            yield self._start(call_id, name)
        row = self.by_id[call_id]
        if row["status"] != "running":
            return
        result = message_text(message)
        if len(result) > 8000:
            result = result[:8000] + "\n…（结果已截断）"
        row["result"] = result
        row["status"] = "error" if getattr(message, "status", "") == "error" else "done"
        yield "tool_result", {"id": call_id, "name": row["name"], "content": result, "status": row["status"]}
        yield "tool_end", {"id": call_id}
