"""
历史会话管理
会话列表 / 消息查询 / 重命名 / 置顶 / 会话删除
"""
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from ..agent_loader import agent_loader

router = APIRouter(prefix="/api/history", tags=["history"])


class ConversationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str | None = Field(default=None, min_length=1, max_length=80)
    pinned: StrictBool | None = None


@router.get("")
async def list_conversations(user_id: str = Query(default="default_user")):
    """获取会话列表"""
    conversations = await agent_loader.get_conversations(user_id)
    return {"conversations": conversations}


@router.get("/{thread_id}/messages")
async def get_messages(thread_id: str):
    """获取指定会话的消息列表"""
    messages = await agent_loader.get_display_messages(thread_id)
    return {"thread_id": thread_id, "messages": messages}


@router.patch("/{thread_id}")
async def update_conversation(thread_id: str, request: ConversationUpdate, user_id: str = Query(default="default_user")):
    """重命名、置顶或取消置顶属于该用户的会话。"""
    changes = request.model_dump(exclude_none=True)
    if not changes:
        raise HTTPException(status_code=422, detail="请提供标题或置顶状态")
    conversation = await agent_loader.update_conversation(thread_id, user_id, **changes)
    if conversation is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    return conversation


@router.delete("/{thread_id}")
async def delete_conversation(thread_id: str):
    """删除会话"""
    await agent_loader.delete_conversation(thread_id)
    return {"success": True, "message": f"会话 {thread_id} 已删除"}
