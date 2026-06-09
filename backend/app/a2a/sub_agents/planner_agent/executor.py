"""Planner Agent executor — 纯 LLM 调用，无 MCP 工具"""

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.types import (
    TaskState,
    TaskStatus,
    TaskStatusUpdateEvent,
    TaskArtifactUpdateEvent,
    Artifact,
    Part,
    Task,
)
from langchain_core.messages import SystemMessage, HumanMessage
from ....services.llm_service import get_llm
from . import PLANNER_AGENT_PROMPT


class PlannerAgentExecutor(AgentExecutor):
    """行程规划 Agent — 单次 LLM 调用，整合所有信息生成 JSON 计划"""

    system_prompt = PLANNER_AGENT_PROMPT

    def _extract_user_message(self, context: RequestContext) -> str:
        """提取规划请求"""
        if context.message and context.message.parts:
            for part in context.message.parts:
                if part.text:
                    return part.text
        return ""

    async def execute(
        self, context: RequestContext, event_queue: EventQueue
    ) -> None:
        query = self._extract_user_message(context)
        task_id = context.task_id or "task"
        context_id = context.context_id or "ctx"

        # 先注册 Task，再发送状态更新（A2A 协议要求）
        await event_queue.enqueue_event(Task(
            id=task_id,
            context_id=context_id,
            status=TaskStatus(state=TaskState.TASK_STATE_SUBMITTED),
        ))

        await event_queue.enqueue_event(TaskStatusUpdateEvent(
            task_id=task_id,
            context_id=context_id,
            status=TaskStatus(state=TaskState.TASK_STATE_WORKING),
        ))

        try:
            llm = get_llm()
            messages = [
                SystemMessage(content=self.system_prompt),
                HumanMessage(content=query),
            ]

            response = await llm.ainvoke(messages)
            result = response.content if hasattr(response, 'content') else str(response)

            await event_queue.enqueue_event(TaskArtifactUpdateEvent(
                task_id=task_id,
                context_id=context_id,
                artifact=Artifact(
                    parts=[Part(text=result)],
                ),
            ))

            await event_queue.enqueue_event(TaskStatusUpdateEvent(
                task_id=task_id,
                context_id=context_id,
                status=TaskStatus(state=TaskState.TASK_STATE_COMPLETED),
            ))

        except Exception as e:
            await event_queue.enqueue_event(TaskArtifactUpdateEvent(
                task_id=task_id,
                context_id=context_id,
                artifact=Artifact(
                    parts=[Part(text=f"[ERROR] 行程规划失败: {e}")],
                ),
            ))
            await event_queue.enqueue_event(TaskStatusUpdateEvent(
                task_id=task_id,
                context_id=context_id,
                status=TaskStatus(state=TaskState.TASK_STATE_FAILED),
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
