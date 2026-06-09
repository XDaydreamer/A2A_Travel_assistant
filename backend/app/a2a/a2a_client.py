"""Internal A2A Client — 封装 ClientFactory 用于同进程 Agent 间通信。

所有子 Agent 运行在同一 FastAPI 进程中，通过 localhost HTTP 通信。
"""

import uuid
from typing import Dict
import httpx
from a2a.client.client_factory import create_client
from a2a.client.client import Client, ClientConfig
from a2a.types import (
    SendMessageRequest,
    Message,
    Part,
    Role,
    StreamResponse,
)


class InternalA2AClient:
    """用于调用同进程内其他 A2A Agent 的客户端。

    使用 a2a.client.client_factory.create_client() 创建具体的 Client 实例，
    然后通过 client.send_message() 发送消息并收集结果。
    """

    def __init__(self, base_url: str = "http://localhost:8000"):
        self._base_url = base_url
        self._clients: Dict[str, Client] = {}
        # LLM 调用较慢，设置 300 秒超时
        self._httpx_client = httpx.AsyncClient(timeout=httpx.Timeout(300.0))

    async def resolve_agent(self, name: str) -> Client:
        """解析指定 Agent 的 Card 并创建 Client"""
        if name in self._clients:
            return self._clients[name]

        url = f"{self._base_url}/a2a/{name}"
        client_config = ClientConfig(httpx_client=self._httpx_client)
        client = await create_client(url, client_config=client_config)
        self._clients[name] = client
        return client

    async def call_agent(self, name: str, message_text: str) -> str:
        """调用指定 Agent，发送文本消息并返回文本结果。

        Args:
            name: Agent 名称 (weather/attraction/hotel/planner)
            message_text: 要发送的文本消息

        Returns:
            Agent 返回的文本结果
        """
        try:
            client = await self.resolve_agent(name)

            msg = Message(
                message_id=str(uuid.uuid4()),
                role=Role.ROLE_USER,
                parts=[Part(text=message_text)],
            )
            request = SendMessageRequest(message=msg)

            full_text = ""
            async for response in client.send_message(request):
                if isinstance(response, StreamResponse):
                    # 流式: artifact_update
                    if response.HasField('artifact_update'):
                        for part in response.artifact_update.artifact.parts:
                            if part.text:
                                full_text += part.text
                    # 非流式: task 的 artifacts
                    if response.HasField('task'):
                        for artifact in response.task.artifacts:
                            for part in artifact.parts:
                                if part.text:
                                    full_text += part.text
                    # 直接返回的 message
                    if response.HasField('message'):
                        for part in response.message.parts:
                            if part.text:
                                full_text += part.text

            return full_text or "[WARN] Agent 返回空结果"

        except Exception as e:
            return f"[ERROR] A2A 调用 {name} Agent 失败: {str(e)}"

    async def close(self) -> None:
        """关闭所有客户端连接"""
        for client in self._clients.values():
            await client.close()
        if self._httpx_client:
            await self._httpx_client.aclose()
        self._clients.clear()
