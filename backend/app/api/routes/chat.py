"""聊天 API 路由 — SSE 流式对话。

普通对话直接调用 LLM，旅行规划通过 A2A 协议调用 Main Agent 编排。
"""

import json
import uuid
import sys
from typing import AsyncGenerator, Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import httpx

from ...db.engine import get_session
from ...db.models import Conversation, Message, TripPlan
from ...models.schemas import ChatRequest
from ...services.llm_service import get_llm

router = APIRouter(prefix="/chat", tags=["聊天"])

CHAT_SYSTEM_PROMPT = """你是 HelloAgents 智能旅行助手，一位专业、友好的旅行规划专家。

## 你的能力
- 回答旅行相关问题（目的地推荐、景点介绍、旅行建议等）
- 帮助用户规划详细的旅行行程
- 提供天气、交通、住宿等实用信息
- 根据用户偏好个性化推荐

## 行为准则
- 保持友好、热情、专业的语气
- 回答简洁有料，不要冗长
- 当用户表达旅行规划意图时，引导其使用旅行规划功能
- 用户提供的信息不足以规划时，适当追问
- 不要编造信息，不确定时诚实告知

## 旅行规划流程
当用户想要规划旅行时：
1. 确认目的地、日期、交通方式、住宿偏好、旅行偏好是否完整
2. 信息不完整时逐一追问（一次不要超过2个问题）
3. 信息充足后询问"还需要补充吗？没有的话我就开始为您规划了？"
4. 用户确认后，将触发规划流程
"""

FOLLOW_UP_PROMPT = """你是旅行规划专家。用户已提供以下旅行设置：

- 目的地: {destination}
- 日期: {start_date} 至 {end_date}
- 交通方式: {transportation}
- 住宿偏好: {accommodation}
- 旅行偏好: {preferences}
- 额外备注: {extra_notes}

请根据以上信息进行适度追问（每次1-2个问题），确保获取以下信息：
1. 有没有特别想去的景点？
2. 饮食上有什么禁忌或过敏食物吗？
3. 有没有其他特殊需求？

如果信息已基本充足，请回复：
"好的，我已经了解了您的需求。还需要补充什么吗？没有的话我就开始为您规划旅行了！"

请保持友好亲切的语气。"""


def _detect_intent(msg: str, has_settings: bool) -> str:
    """检测用户意图"""
    msg_lower = msg.strip().lower()
    confirm = [
        "开始规划", "开始吧", "规划吧", "做规划", "帮我规划",
        "生成计划", "生成规划", "没有补充", "不需要补充", "没有了",
        "就这些", "够了", "可以了", "是的", "开始", "确认",
        "好的", "可以", "行", "没问题", "好", "ok", "yes", "go", "start",
    ]
    if has_settings and any(kw in msg_lower for kw in confirm):
        return "start_planning"

    replan = ["重新规划", "不满意", "修改", "改一下", "重来", "换一个", "再规划", "不好"]
    if has_settings and any(kw in msg_lower for kw in replan):
        return "replan"

    return "normal_chat"


async def _stream_chat_response(
    conversation_id: str,
    user_message: str,
    db: AsyncSession,
) -> AsyncGenerator[str, None]:
    """生成 SSE 流式响应"""
    try:
        # ── 保存用户消息 ──
        user_msg = Message(
            conversation_id=conversation_id,
            role="user",
            content=user_message,
        )
        db.add(user_msg)

        conv_result = await db.execute(
            select(Conversation).where(Conversation.id == conversation_id)
        )
        conv = conv_result.scalar_one_or_none()
        if conv:
            from datetime import datetime, timezone
            conv.updated_at = datetime.now(timezone.utc)
            msg_count_result = await db.execute(
                select(Message).where(
                    Message.conversation_id == conversation_id,
                    Message.role == "user",
                )
            )
            if len(msg_count_result.scalars().all()) <= 1:
                title = user_message[:30] + ("..." if len(user_message) > 30 else "")
                conv.title = title

        await db.commit()
        await db.refresh(user_msg)
        yield f"data: {json.dumps({'type': 'user_saved', 'message_id': str(user_msg.id)}, ensure_ascii=False)}\n\n"

        # ── 获取上下文 ──
        history_result = await db.execute(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at)
        )
        history = history_result.scalars().all()
        chat_history = [
            {"role": m.role, "content": m.content}
            for m in history
        ]

        from ...db.models import TripSetting as TripSettingModel
        setting_result = await db.execute(
            select(TripSettingModel).where(TripSettingModel.conversation_id == conversation_id)
        )
        trip_setting_row = setting_result.scalar_one_or_none()
        has_settings = trip_setting_row is not None

        intent = _detect_intent(user_message, has_settings)

        # ── 规划模式：通过 A2A 协议调用 Main Agent ──
        if intent == "start_planning" and trip_setting_row:
            async for chunk in _handle_planning(conversation_id, trip_setting_row, db):
                yield chunk
            return

        if intent == "replan" and trip_setting_row:
            extra = trip_setting_row.extra_notes or ""
            trip_setting_row.extra_notes = f"{extra}\n[用户反馈]: {user_message}"
            await db.commit()
            async for chunk in _handle_planning(conversation_id, trip_setting_row, db):
                yield chunk
            return

        # ── 普通对话：直接调用 LLM 流式生成 ──
        from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

        messages = [SystemMessage(content=CHAT_SYSTEM_PROMPT)]

        # 添加旅行设置上下文
        if trip_setting_row:
            prefs = trip_setting_row.preferences or []
            prefs_str = ", ".join(prefs if isinstance(prefs, list) else [])
            ctx = (
                f"\n\n[用户已设置的旅行偏好]\n"
                f"- 目的地: {trip_setting_row.destination}\n"
                f"- 日期: {trip_setting_row.start_date} 至 {trip_setting_row.end_date}\n"
                f"- 交通方式: {trip_setting_row.transportation}\n"
                f"- 住宿偏好: {trip_setting_row.accommodation}\n"
                f"- 旅行偏好: {prefs_str or '未指定'}\n"
                f"- 额外备注: {trip_setting_row.extra_notes or '无'}"
            )
            messages.append(SystemMessage(content=ctx))

        # 追问阶段
        assistant_msgs = [m for m in chat_history if m["role"] == "assistant"]
        if trip_setting_row and len(assistant_msgs) <= 1:
            prefs = trip_setting_row.preferences or []
            prefs_str = ", ".join(prefs if isinstance(prefs, list) else [])
            follow_up = FOLLOW_UP_PROMPT.format(
                destination=trip_setting_row.destination,
                start_date=trip_setting_row.start_date,
                end_date=trip_setting_row.end_date,
                transportation=trip_setting_row.transportation,
                accommodation=trip_setting_row.accommodation,
                preferences=prefs_str or "未指定",
                extra_notes=trip_setting_row.extra_notes or "无",
            )
            messages = [
                SystemMessage(content=follow_up),
                HumanMessage(content=user_message),
            ]
        else:
            for m in chat_history[-20:]:
                role = m.get("role", "")
                content = m.get("content", "")
                if role == "user":
                    messages.append(HumanMessage(content=content))
                elif role == "assistant":
                    messages.append(AIMessage(content=content))

        # 流式调用 LLM
        llm = get_llm()
        full_content = ""
        try:
            async for chunk in llm.astream(messages):
                if hasattr(chunk, 'content') and chunk.content:
                    full_content += chunk.content
                    yield f"data: {json.dumps({'type': 'token', 'content': chunk.content}, ensure_ascii=False)}\n\n"
        except Exception as stream_err:
            # 回退到非流式
            print(f"[chat.py] 流式失败，回退非流式: {stream_err}")
            response = await llm.ainvoke(messages)
            full_content = response.content if hasattr(response, 'content') else str(response)
            yield f"data: {json.dumps({'type': 'token', 'content': full_content}, ensure_ascii=False)}\n\n"

        # 保存助手消息
        if full_content:
            assistant_msg = Message(
                conversation_id=conversation_id,
                role="assistant",
                content=full_content,
            )
            db.add(assistant_msg)
            await db.commit()
            await db.refresh(assistant_msg)
            yield f"data: {json.dumps({'type': 'done', 'message_id': str(assistant_msg.id)}, ensure_ascii=False)}\n\n"
        else:
            yield f"data: {json.dumps({'type': 'error', 'content': 'LLM 返回空内容，请检查 API Key 配置'}, ensure_ascii=False)}\n\n"

    except Exception as e:
        import traceback
        traceback.print_exc()
        yield f"data: {json.dumps({'type': 'error', 'content': str(e)}, ensure_ascii=False)}\n\n"


async def _handle_planning(
    conversation_id: str,
    trip_setting_row,
    db: AsyncSession,
) -> AsyncGenerator[str, None]:
    """直接调用 Main Agent executor 执行旅行规划（进度实时反馈）"""
    yield f"data: {json.dumps({'type': 'token', 'content': '好的，我现在开始为您规划旅行！请稍等...\n\n'}, ensure_ascii=False)}\n\n"

    prefs = trip_setting_row.preferences if isinstance(trip_setting_row.preferences, list) else []
    prefs_str = ", ".join(prefs) if prefs else ""

    from a2a.types import Message as A2AMessage, Part, Role, SendMessageRequest as A2ASendReq
    from a2a.server.context import ServerCallContext
    from a2a.server.agent_execution import SimpleRequestContextBuilder
    from a2a.server.events import EventQueueLegacy, EventConsumer
    from ...a2a.main_agent.executor import MainAgentExecutor

    plan_query = (
        f"请规划旅行: 目的地={trip_setting_row.destination}, "
        f"日期={trip_setting_row.start_date}至{trip_setting_row.end_date}, "
        f"天数={(trip_setting_row.end_date - trip_setting_row.start_date).days + 1}天, "
        f"交通={trip_setting_row.transportation}, 住宿={trip_setting_row.accommodation}, "
        f"偏好={prefs_str}, 额外要求={trip_setting_row.extra_notes or '无'}"
    )

    trip_setting_dict = {
        "destination": trip_setting_row.destination,
        "start_date": str(trip_setting_row.start_date),
        "end_date": str(trip_setting_row.end_date),
        "transportation": trip_setting_row.transportation,
        "accommodation": trip_setting_row.accommodation,
        "preferences": prefs,
        "extra_notes": trip_setting_row.extra_notes or "",
    }

    a2a_msg = A2AMessage(
        message_id=str(uuid.uuid4()),
        role=Role.ROLE_USER,
        parts=[Part(text=plan_query)],
        metadata={
            "chat_history": "[]",
            "trip_setting": json.dumps(trip_setting_dict, ensure_ascii=False),
            "force_planning": "true",
        },
    )
    send_params = A2ASendReq(message=a2a_msg)

    executor = MainAgentExecutor()
    event_queue = EventQueueLegacy()
    call_ctx = ServerCallContext(state={}, requested_extensions=set())
    builder = SimpleRequestContextBuilder()
    ctx = await builder.build(
        context=call_ctx,
        params=send_params,
        task_id=str(uuid.uuid4()),
        context_id=conversation_id,
    )

    plan_json_str: str | None = None
    full_response = ""
    assistant_content = ""

    try:
        # 在后台运行 executor，同时在事件队列中收集
        import asyncio as _asyncio
        consumer = EventConsumer(event_queue)
        execute_task = _asyncio.ensure_future(executor.execute(ctx, event_queue))
        execute_task.add_done_callback(consumer.agent_task_callback)

        # 消费事件流
        event_count = 0
        async for event in consumer.consume_all():
            event_count += 1
            if hasattr(event, 'artifact') and event.artifact:
                for part in event.artifact.parts:
                    if part.text:
                        text = part.text
                        assistant_content += text
                        # 仅将非规划完成消息作为 token 发送
                        if "[ERROR]" in text:
                            yield f"data: {json.dumps({'type': 'error', 'content': text}, ensure_ascii=False)}\n\n"
                        else:
                            full_response += text
                            yield f"data: {json.dumps({'type': 'token', 'content': text}, ensure_ascii=False)}\n\n"

                # 检查 plan_ready
                if event.artifact.metadata:
                    meta = {}
                    for k, v in event.artifact.metadata.items():
                        meta[k] = v
                    if meta.get("type") == "plan_ready":
                        plan_json_str = meta.get("plan_json", "")

            if hasattr(event, 'status') and event.status:
                state = event.status.state
                if state == 3:  # COMPLETED
                    pass  # 正常完成
                elif state == 4:  # FAILED
                    yield f"data: {json.dumps({'type': 'error', 'content': 'A2A 规划执行失败'}, ensure_ascii=False)}\n\n"

        await execute_task

    except Exception as exec_err:
        yield f"data: {json.dumps({'type': 'error', 'content': f'规划执行失败: {exec_err}'}, ensure_ascii=False)}\n\n"
        return

    # 保存规划结果
    plan_id = None
    if plan_json_str:
        try:
            plan_data = json.loads(plan_json_str)
            plan_record = TripPlan(
                conversation_id=conversation_id,
                plan_json=plan_data,
                status="final",
                version=1,
            )
            db.add(plan_record)
            await db.commit()
            await db.refresh(plan_record)
            plan_id = str(plan_record.id)

            completion_msg = (
                f"\n旅行规划已完成！\n\n"
                f"为您规划了{trip_setting_row.destination}的旅行行程，"
                f"包括景点安排、住宿推荐、餐饮建议、天气预报和预算明细。\n\n"
                f"[点击查看详细规划结果](/plan-result/{plan_id})"
            )
            yield f"data: {json.dumps({'type': 'plan_ready', 'plan_id': plan_id, 'message': completion_msg}, ensure_ascii=False)}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'content': f'规划结果解析失败: {e}'}, ensure_ascii=False)}\n\n"

    # 保存助手消息
    content_to_save = assistant_content or full_response
    if content_to_save:
        assistant_msg = Message(conversation_id=conversation_id, role="assistant", content=content_to_save)
        db.add(assistant_msg)
        await db.commit()

    yield f"data: {json.dumps({'type': 'done'}, ensure_ascii=False)}\n\n"


@router.post("/{conversation_id}")
async def chat(
    conversation_id: str,
    req: ChatRequest,
    db: AsyncSession = Depends(get_session),
):
    """发送消息并获取流式回复（SSE）"""
    conv_result = await db.execute(
        select(Conversation).where(Conversation.id == conversation_id)
    )
    if not conv_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="会话不存在")

    if req.stream:
        return StreamingResponse(
            _stream_chat_response(conversation_id, req.message, db),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )
    else:
        full_content = ""
        async for chunk in _stream_chat_response(conversation_id, req.message, db):
            if "data:" in chunk:
                try:
                    data_str = chunk.split("data: ", 1)[1].strip()
                    data = json.loads(data_str)
                    if data.get("type") == "token":
                        full_content += data.get("content", "")
                except (json.JSONDecodeError, IndexError):
                    pass
        return {"success": True, "content": full_content, "message_id": None, "plan_ready": False, "plan_id": None}
