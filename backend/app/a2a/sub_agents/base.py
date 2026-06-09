"""BaseSubAgentExecutor — 子 Agent 共享基类。

提供 ReAct 循环逻辑 + MCP 工具过滤，子类只需指定 system_prompt 和 tool_names。
"""

from typing import List, Optional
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
    Task,
)
from langchain_core.messages import SystemMessage, HumanMessage, ToolMessage
from langchain_core.tools import BaseTool
from ...services.llm_service import get_llm
from ...services.amap_service import get_amap_tools


class BaseSubAgentExecutor(AgentExecutor):
    """子 Agent 共享基类 — ReAct 循环 + MCP 工具过滤。

    子类需要:
    - 设置 system_prompt (str)
    - 设置 tool_names (list[str] | None, None 表示使用全部工具)
    - 可选: 覆写 _build_query(context) 自定义查询构建
    """

    system_prompt: str = ""
    tool_names: Optional[List[str]] = None
    max_iterations: int = 10

    def _get_tools(self) -> List[BaseTool]:
        """获取过滤后的 MCP 工具列表"""
        all_tools = get_amap_tools()
        if self.tool_names is None:
            return all_tools
        return [t for t in all_tools if t.name in self.tool_names]

    def _extract_user_message(self, context: RequestContext) -> str:
        """从 A2A 请求上下文中提取用户文本消息"""
        if context.message and context.message.parts:
            for part in context.message.parts:
                if part.text:
                    return part.text
        return ""

    def _build_query(self, context: RequestContext) -> str:
        """构建发送给 LLM 的查询。子类可覆写。"""
        return self._extract_user_message(context)

    async def execute(
        self, context: RequestContext, event_queue: EventQueue
    ) -> None:
        """执行 ReAct 循环，查询 MCP 工具并返回结果"""
        query = self._build_query(context)
        task_id = context.task_id or "task"
        context_id = context.context_id or "ctx"

        # 先注册 Task，再发送状态更新（A2A 协议要求）
        await event_queue.enqueue_event(Task(
            id=task_id,
            context_id=context_id,
            status=TaskStatus(state=TaskState.TASK_STATE_SUBMITTED),
        ))

        # 通知 WORKING
        await event_queue.enqueue_event(TaskStatusUpdateEvent(
            task_id=task_id,
            context_id=context_id,
            status=TaskStatus(state=TaskState.TASK_STATE_WORKING),
        ))

        try:
            llm = get_llm()
            tools = self._get_tools()

            if not tools:
                await self._send_error(event_queue, task_id, context_id, "没有可用的 MCP 工具")
                return

            llm_with_tools = llm.bind_tools(tools)
            messages = [
                SystemMessage(content=self.system_prompt),
                HumanMessage(content=query),
            ]

            full_result = ""

            for iteration in range(self.max_iterations):
                response = await llm_with_tools.ainvoke(messages)
                messages.append(response)

                # 发送中间状态（作为 artifact chunk）
                if response.content:
                    chunk = response.content[:200] if iteration == 0 else ""
                    if chunk:
                        await event_queue.enqueue_event(TaskArtifactUpdateEvent(
                            task_id=task_id,
                            context_id=context_id,
                            artifact=Artifact(
                                parts=[Part(text=chunk)],
                            ),
                        ))

                if not response.tool_calls:
                    full_result = response.content if response.content else ""
                    break

                # 执行工具调用
                for tc in response.tool_calls:
                    tool = next((t for t in tools if t.name == tc["name"]), None)
                    if tool is None:
                        messages.append(ToolMessage(
                            content=f"Error: tool '{tc['name']}' not found",
                            tool_call_id=tc["id"],
                        ))
                    else:
                        try:
                            result = await tool.ainvoke(tc["args"])
                            messages.append(ToolMessage(
                                content=str(result),
                                tool_call_id=tc["id"],
                            ))
                            full_result += f"\n[{tc['name']}]: {str(result)[:500]}"
                        except Exception as e:
                            messages.append(ToolMessage(
                                content=f"Tool error: {e}",
                                tool_call_id=tc["id"],
                            ))

            # 发送最终结果
            await event_queue.enqueue_event(TaskArtifactUpdateEvent(
                task_id=task_id,
                context_id=context_id,
                artifact=Artifact(
                    parts=[Part(text=full_result or "[WARN] 未能获取有效结果")],
                ),
            ))

            await event_queue.enqueue_event(TaskStatusUpdateEvent(
                task_id=task_id,
                context_id=context_id,
                status=TaskStatus(state=TaskState.TASK_STATE_COMPLETED),
            ))

        except Exception as e:
            await self._send_error(event_queue, task_id, context_id, str(e))

    async def _send_error(
        self,
        event_queue: EventQueue,
        task_id: str,
        context_id: str,
        error_msg: str,
    ) -> None:
        """发送错误状态"""
        await event_queue.enqueue_event(TaskArtifactUpdateEvent(
            task_id=task_id,
            context_id=context_id,
            artifact=Artifact(
                parts=[Part(text=f"[ERROR] {error_msg}")],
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
