"""Main Agent Executor — 编排者 + A2A Client

负责:
1. 普通对话 (chat): 意图检测 + 追问 + 知识库检索 + LLM 流式生成
2. 旅行规划 (plan_trip): 并行调用 Weather/Attraction/Hotel 子Agent → Planner → 保存结果
"""

import json
import asyncio
import uuid
from datetime import datetime
from typing import Dict, Any, Optional, List

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.types import (
    TaskState,
    TaskStatus,
    TaskStatusUpdateEvent,
    TaskArtifactUpdateEvent,
    Artifact,
    Part,
    Message,
    Role,
)
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from .prompts import CHAT_SYSTEM_PROMPT, FOLLOW_UP_PROMPT
from ..a2a_client import InternalA2AClient
from ...services.llm_service import get_llm


class MainAgentExecutor(AgentExecutor):
    """Main Travel Agent — A2A Server + Client 双角色"""

    def __init__(self):
        self._a2a_client: Optional[InternalA2AClient] = None

    @property
    def a2a_client(self) -> InternalA2AClient:
        if self._a2a_client is None:
            self._a2a_client = InternalA2AClient()
        return self._a2a_client

    def _extract_user_message(self, context: RequestContext) -> str:
        if context.message and context.message.parts:
            for part in context.message.parts:
                if part.text:
                    return part.text
        return ""

    def _extract_metadata(self, context: RequestContext) -> Dict[str, Any]:
        """从 context 中提取附加的元数据 (chat.py 注入的聊天历史/旅行设置)"""
        metadata = {}
        if context.message and context.message.metadata:
            for k, v in context.message.metadata.items():
                if isinstance(v, str):
                    try:
                        metadata[k] = json.loads(v)
                    except (json.JSONDecodeError, TypeError):
                        metadata[k] = v
                else:
                    metadata[k] = v
        return metadata

    def _detect_intent(
        self, user_message: str, trip_setting: Optional[Dict] = None,
        metadata: Optional[Dict] = None,
    ) -> str:
        """检测用户意图"""
        # force_planning 标记 (来自 trip.py 的旧版 API)
        if metadata and metadata.get("force_planning"):
            return "start_planning"

        msg_lower = user_message.strip().lower()

        # 包含"请规划旅行"且有设置时直接规划
        if trip_setting and "请规划旅行" in msg_lower:
            return "start_planning"

        confirm_keywords = [
            "开始规划", "开始吧", "好的", "可以", "行", "没问题",
            "规划吧", "做规划", "帮我规划", "生成计划", "生成规划",
            "没有补充", "不需要补充", "没有了", "就这些", "够了",
            "可以了", "是的", "对", "嗯", "好", "ok", "yes",
            "go", "start", "开始", "确认",
        ]
        if trip_setting and any(kw in msg_lower for kw in confirm_keywords):
            return "start_planning"

        replan_keywords = [
            "重新规划", "不满意", "修改一下", "改一下", "重来",
            "这个不行", "换一个", "再规划", "不好",
        ]
        if trip_setting and any(kw in msg_lower for kw in replan_keywords):
            return "replan"

        return "normal_chat"

    def _is_first_interaction_after_settings(
        self, chat_history: List[Dict[str, str]]
    ) -> bool:
        """判断是否是设置完成后的首次交互"""
        assistant_msgs = [m for m in chat_history if m.get("role") == "assistant"]
        return len(assistant_msgs) <= 1

    async def execute(
        self, context: RequestContext, event_queue: EventQueue
    ) -> None:
        """执行对话或规划编排"""
        user_message = self._extract_user_message(context)
        metadata = self._extract_metadata(context)
        task_id = context.task_id or "task"
        context_id = context.context_id or "ctx"

        trip_setting = metadata.get("trip_setting")
        chat_history: List[Dict[str, str]] = metadata.get("chat_history", [])

        # 检查 LLM 配置
        from ...config import get_settings
        try:
            settings = get_settings()
            if not settings.llm_api_key:
                await self._send_text_chunk(
                    event_queue, task_id, context_id,
                    "[ERROR] LLM API Key 未配置。请在 .env 文件中设置 LLM_API_KEY。"
                )
                await event_queue.enqueue_event(TaskStatusUpdateEvent(
                    task_id=task_id,
                    context_id=context_id,
                    status=TaskStatus(state=TaskState.TASK_STATE_FAILED),
                ))
                return
            # 验证 LLM 可以初始化
            from ...services.llm_service import get_llm
            get_llm()
        except Exception as e:
            await self._send_text_chunk(
                event_queue, task_id, context_id,
                f"[ERROR] LLM 初始化失败: {e}"
            )
            await event_queue.enqueue_event(TaskStatusUpdateEvent(
                task_id=task_id,
                context_id=context_id,
                status=TaskStatus(state=TaskState.TASK_STATE_FAILED),
            ))
            return

        # 通知 WORKING
        await event_queue.enqueue_event(TaskStatusUpdateEvent(
            task_id=task_id,
            context_id=context_id,
            status=TaskStatus(state=TaskState.TASK_STATE_WORKING),
        ))

        try:
            intent = self._detect_intent(user_message, trip_setting, metadata)

            if intent == "start_planning" and trip_setting:
                # ── 规划模式 ──
                await self._handle_planning(
                    trip_setting, task_id, context_id, event_queue
                )
            elif intent == "replan" and trip_setting:
                # ── 重规划模式 ──
                await self._send_text_chunk(
                    event_queue, task_id, context_id,
                    "好的，我了解您的不满意之处。让我根据您的反馈重新规划...\n\n"
                )
                # 将反馈加入 extra_notes
                extra = trip_setting.get("extra_notes", "") or ""
                trip_setting["extra_notes"] = f"{extra}\n[用户反馈]: {user_message}"
                await self._handle_planning(
                    trip_setting, task_id, context_id, event_queue
                )
            else:
                # ── 普通对话模式 ──
                await self._handle_chat(
                    user_message, chat_history, trip_setting,
                    task_id, context_id, event_queue
                )

            await event_queue.enqueue_event(TaskStatusUpdateEvent(
                task_id=task_id,
                context_id=context_id,
                status=TaskStatus(state=TaskState.TASK_STATE_COMPLETED),
            ))

        except Exception as e:
            await self._send_text_chunk(
                event_queue, task_id, context_id,
                f"[ERROR] {str(e)}"
            )
            await event_queue.enqueue_event(TaskStatusUpdateEvent(
                task_id=task_id,
                context_id=context_id,
                status=TaskStatus(state=TaskState.TASK_STATE_FAILED),
            ))

    async def _handle_chat(
        self,
        user_message: str,
        chat_history: List[Dict[str, str]],
        trip_setting: Optional[Dict],
        task_id: str,
        context_id: str,
        event_queue: EventQueue,
    ) -> None:
        """处理普通对话 (含流式输出)"""
        # 构建消息
        messages = [SystemMessage(content=CHAT_SYSTEM_PROMPT)]

        # 添加旅行设置上下文
        if trip_setting:
            prefs = trip_setting.get("preferences", []) or []
            prefs_str = ", ".join(prefs) if isinstance(prefs, list) else str(prefs)
            context_text = (
                f"\n\n[用户已设置的旅行偏好]\n"
                f"- 目的地: {trip_setting.get('destination', '')}\n"
                f"- 日期: {trip_setting.get('start_date', '')} 至 {trip_setting.get('end_date', '')}\n"
                f"- 交通方式: {trip_setting.get('transportation', '')}\n"
                f"- 住宿偏好: {trip_setting.get('accommodation', '')}\n"
                f"- 旅行偏好: {prefs_str or '未指定'}\n"
                f"- 额外备注: {trip_setting.get('extra_notes', '') or '无'}"
            )
            messages.append(SystemMessage(content=context_text))

        # 添加历史对话
        for m in chat_history[-20:]:
            role = m.get("role", "")
            content = m.get("content", "")
            if role == "user":
                messages.append(HumanMessage(content=content))
            elif role == "assistant":
                messages.append(AIMessage(content=content))
            elif role == "system":
                messages.append(SystemMessage(content=content))

        # 如果是追问阶段
        if trip_setting and self._is_first_interaction_after_settings(chat_history):
            prefs = trip_setting.get("preferences", []) or []
            prefs_str = ", ".join(prefs) if isinstance(prefs, list) else str(prefs)
            follow_up_prompt = FOLLOW_UP_PROMPT.format(
                destination=trip_setting.get("destination", ""),
                start_date=trip_setting.get("start_date", ""),
                end_date=trip_setting.get("end_date", ""),
                transportation=trip_setting.get("transportation", ""),
                accommodation=trip_setting.get("accommodation", ""),
                preferences=prefs_str or "未指定",
                extra_notes=trip_setting.get("extra_notes", "") or "无",
            )
            messages = [
                SystemMessage(content=follow_up_prompt),
                HumanMessage(content=user_message),
            ]

        # 流式调用 LLM
        llm = get_llm()
        full_content = ""
        try:
            async for chunk in llm.astream(messages):
                if hasattr(chunk, 'content') and chunk.content:
                    full_content += chunk.content
                    await self._send_text_chunk(
                        event_queue, task_id, context_id, chunk.content
                    )
        except Exception:
            response = await llm.ainvoke(messages)
            content = response.content if hasattr(response, 'content') else str(response)
            full_content = content
            await self._send_text_chunk(event_queue, task_id, context_id, content)

        # 发送最终 artifact (完整回复)
        await event_queue.enqueue_event(TaskArtifactUpdateEvent(
            task_id=task_id,
            context_id=context_id,
            artifact=Artifact(
                parts=[Part(text=full_content)],
                metadata={"type": "chat_response"},
            ),
        ))

    async def _handle_planning(
        self,
        trip_setting: Dict[str, Any],
        task_id: str,
        context_id: str,
        event_queue: EventQueue,
    ) -> None:
        """编排旅行规划流程"""
        city = trip_setting.get("destination", "")
        start_date = trip_setting.get("start_date", "")
        end_date = trip_setting.get("end_date", "")
        preferences = trip_setting.get("preferences", []) or []
        prefs_str = ", ".join(preferences) if isinstance(preferences, list) else str(preferences)
        accommodation = trip_setting.get("accommodation", "经济型酒店")
        transportation = trip_setting.get("transportation", "公共交通")
        extra_notes = trip_setting.get("extra_notes", "") or ""

        # 阶段1: 并行调用 3 个子 Agent
        await self._send_text_chunk(
            event_queue, task_id, context_id,
            "好的，我现在开始为您规划旅行！请稍等...\n\n"
        )
        await self._send_text_chunk(
            event_queue, task_id, context_id,
            f"🔍 正在搜索{start_date}至{end_date}{city}的旅游信息...\n"
        )

        weather_query = (
            f"请查询{city}的天气信息，从{start_date}到{end_date}每一天的天气。"
        )
        attraction_query = (
            f"请搜索{city}的{prefs_str}相关景点，返回每个景点的详细信息"
            f"(名称、地址、坐标、描述、建议游览时间、门票价格)。"
        )
        hotel_query = (
            f"请搜索{city}的{accommodation}，返回详细的酒店信息"
            f"(名称、地址、坐标、价格范围、评分)。"
        )

        results = await asyncio.gather(
            self.a2a_client.call_agent("weather", weather_query),
            self.a2a_client.call_agent("attraction", attraction_query),
            self.a2a_client.call_agent("hotel", hotel_query),
            return_exceptions=True,
        )

        weather_result = self._unwrap_result(results[0], "天气查询")
        attraction_result = self._unwrap_result(results[1], "景点搜索")
        hotel_result = self._unwrap_result(results[2], "酒店搜索")

        await self._send_text_chunk(
            event_queue, task_id, context_id,
            "✅ 景点、天气、酒店信息查询完成，正在生成计划...\n"
        )

        # 阶段2: 调用 Planner
        planner_query = self._build_planner_query(
            city, start_date, end_date,
            transportation, accommodation, prefs_str, extra_notes,
            weather_result, attraction_result, hotel_result,
        )

        plan_json = await self.a2a_client.call_agent("planner", planner_query)

        # 尝试解析并美化
        try:
            from ...models.schemas import TripPlan
            json_str = self._extract_json(plan_json)
            plan_data = json.loads(json_str)
            TripPlan(**plan_data)  # 验证

            # 发送 plan_ready 标记到 artifact metadata
            await event_queue.enqueue_event(TaskArtifactUpdateEvent(
                task_id=task_id,
                context_id=context_id,
                artifact=Artifact(
                    parts=[Part(text=json.dumps(plan_data, ensure_ascii=False))],
                    metadata={
                        "type": "plan_ready",
                        "plan_json": json.dumps(plan_data, ensure_ascii=False),
                        "city": city,
                    },
                ),
            ))

            # 计算天数
            try:
                s = datetime.strptime(start_date, "%Y-%m-%d")
                e = datetime.strptime(end_date, "%Y-%m-%d")
                days = (e - s).days + 1
            except Exception:
                days = len(plan_data.get("days", []))

            await self._send_text_chunk(
                event_queue, task_id, context_id,
                f"\n✅ 旅行规划已完成！\n\n"
                f"为您规划了{city}{days}日游行程，"
                f"包括景点安排、住宿推荐、餐饮建议、天气预报和预算明细。\n"
            )

        except Exception as parse_err:
            # 解析失败，返回原始内容
            await event_queue.enqueue_event(TaskArtifactUpdateEvent(
                task_id=task_id,
                context_id=context_id,
                artifact=Artifact(
                    parts=[Part(text=plan_json)],
                    metadata={"type": "plan_raw", "error": str(parse_err)},
                ),
            ))
            await self._send_text_chunk(
                event_queue, task_id, context_id,
                f"\n⚠️ 计划已生成但格式解析失败: {parse_err}\n"
            )

    def _build_planner_query(
        self,
        city: str, start_date: str, end_date: str,
        transportation: str, accommodation: str,
        prefs_str: str, extra_notes: str,
        weather_result: str, attraction_result: str, hotel_result: str,
    ) -> str:
        """构建发送给 Planner 的查询"""
        return f"""请根据以下信息生成{city}的旅行计划:

**基本信息:**
- 城市: {city}
- 日期: {start_date} 至 {end_date}
- 交通方式: {transportation}
- 住宿偏好: {accommodation}
- 旅行偏好: {prefs_str or '无'}
- 额外要求: {extra_notes or '无'}

**景点信息:**
{attraction_result or '无景点数据'}

**天气信息:**
{weather_result or '无天气数据'}

**酒店信息:**
{hotel_result or '无酒店数据'}

请严格按照JSON格式返回完整的旅行计划。"""

    def _extract_json(self, response: str) -> str:
        """从响应中提取 JSON 字符串"""
        if "```json" in response:
            start = response.find("```json") + 7
            end = response.find("```", start)
            return response[start:end].strip()
        elif "```" in response:
            start = response.find("```") + 3
            end = response.find("```", start)
            return response[start:end].strip()
        elif "{" in response and "}" in response:
            start = response.find("{")
            end = response.rfind("}") + 1
            return response[start:end]
        else:
            return response

    def _unwrap_result(self, result, agent_name: str) -> str:
        """解包 asyncio.gather 结果"""
        if isinstance(result, Exception):
            return f"[ERROR] {agent_name}调用失败: {result}"
        if result is None:
            return f"[ERROR] {agent_name}返回空结果"
        return str(result)

    async def _send_text_chunk(
        self,
        event_queue: EventQueue,
        task_id: str,
        context_id: str,
        text: str,
    ) -> None:
        """发送文本片段 (流式输出)"""
        await event_queue.enqueue_event(TaskArtifactUpdateEvent(
            task_id=task_id,
            context_id=context_id,
            artifact=Artifact(
                parts=[Part(text=text)],
            ),
        ))

    async def cancel(
        self, context: RequestContext, event_queue: EventQueue
    ) -> None:
        """取消任务"""
        await event_queue.enqueue_event(TaskStatusUpdateEvent(
            task_id=context.task_id or "task",
            context_id=context.context_id or "ctx",
            status=TaskStatus(state=TaskState.TASK_STATE_CANCELED),
        ))
