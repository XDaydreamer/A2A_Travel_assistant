"""会话与消息 API 路由"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from ...db.engine import get_session
from ...db.models import Conversation, Message, TripPlan, TripSetting
from ...models.schemas import (
    ConversationResponse,
    ConversationListResponse,
    MessageResponse,
    MessageListResponse,
    CreateConversationRequest,
    AddMessageRequest,
    ApiResponse,
)

router = APIRouter(prefix="/conversations", tags=["会话管理"])


# ── 会话 CRUD ──

@router.get("", response_model=ConversationListResponse)
async def list_conversations(
    db: AsyncSession = Depends(get_session),
):
    """获取会话列表（按更新时间降序）"""
    result = await db.execute(
        select(Conversation)
        .order_by(desc(Conversation.updated_at))
    )
    conversations = result.scalars().all()
    return ConversationListResponse(
        success=True,
        data=[c.to_dict() for c in conversations],
    )


@router.post("", response_model=ApiResponse)
async def create_conversation(
    req: CreateConversationRequest = None,
    db: AsyncSession = Depends(get_session),
):
    """创建新会话"""
    conv = Conversation(
        title=req.title if req and req.title else "新会话",
    )
    db.add(conv)
    await db.commit()
    await db.refresh(conv)
    return ApiResponse(
        success=True,
        message="会话创建成功",
        data=conv.to_dict(),
    )


@router.get("/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(
    conversation_id: str,
    db: AsyncSession = Depends(get_session),
):
    """获取会话详情"""
    result = await db.execute(
        select(Conversation).where(Conversation.id == conversation_id)
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="会话不存在")
    return ConversationResponse(success=True, data=conv.to_dict())


@router.delete("/{conversation_id}", response_model=ApiResponse)
async def delete_conversation(
    conversation_id: str,
    db: AsyncSession = Depends(get_session),
):
    """删除会话（级联删除消息、设置、规划）"""
    result = await db.execute(
        select(Conversation).where(Conversation.id == conversation_id)
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="会话不存在")
    await db.delete(conv)
    await db.commit()
    return ApiResponse(success=True, message="会话已删除")


# ── 消息 CRUD ──

@router.get("/{conversation_id}/messages", response_model=MessageListResponse)
async def list_messages(
    conversation_id: str,
    limit: int = 100,
    before_id: str = None,
    db: AsyncSession = Depends(get_session),
):
    """获取会话的消息列表（支持分页加载历史）"""
    query = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
    )
    if before_id:
        # 加载更早的消息
        before_result = await db.execute(
            select(Message.created_at).where(Message.id == before_id)
        )
        before_ts = before_result.scalar_one_or_none()
        if before_ts:
            query = query.where(Message.created_at < before_ts)

    query = query.order_by(desc(Message.created_at)).limit(limit)
    result = await db.execute(query)
    messages = result.scalars().all()

    # 反转回时间正序
    messages_list = [m.to_dict() for m in reversed(messages)]

    return MessageListResponse(
        success=True,
        data=messages_list,
        total=len(messages_list),
    )


@router.post("/{conversation_id}/messages", response_model=ApiResponse)
async def add_message(
    conversation_id: str,
    req: AddMessageRequest,
    db: AsyncSession = Depends(get_session),
):
    """往会话添加消息"""
    # 验证会话存在
    conv_result = await db.execute(
        select(Conversation).where(Conversation.id == conversation_id)
    )
    conv = conv_result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="会话不存在")

    msg = Message(
        conversation_id=conversation_id,
        role=req.role,
        content=req.content,
        metadata_=req.metadata or {},
    )
    db.add(msg)

    # 自动更新会话标题（取用户第一条消息的前30字）
    if req.role == "user":
        msg_count_result = await db.execute(
            select(Message).where(
                Message.conversation_id == conversation_id,
                Message.role == "user",
            )
        )
        user_msg_count = len(msg_count_result.scalars().all())
        if user_msg_count == 0:  # 这是第一条用户消息
            title = req.content[:30] + ("..." if len(req.content) > 30 else "")
            conv.title = title

    # 更新会话时间
    from datetime import datetime, timezone
    conv.updated_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(msg)

    return ApiResponse(
        success=True,
        message="消息添加成功",
        data=msg.to_dict(),
    )
