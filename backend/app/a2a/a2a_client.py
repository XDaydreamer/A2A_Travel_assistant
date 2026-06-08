"""Internal A2A Client — 封装 A2ACardResolver + Client 用于同进程 Agent 间通信。

所有子 Agent 运行在同一 FastAPI 进程中，通过 localhost HTTP 通信。
"""

import uuid
from typing import Optional, Dict
import httpx
from a2a.client import A2ACardResolver
from a2a.client.client import Client
from a2a.types import (
    SendMessageRequest,
    Message,
    Part,
    Role,
    StreamResponse,
)


class InternalA2AClient:
    """用于调用同进程内其他 A2A Agent 的客户端。

    使用 httpx AsyncClient + A2ACardResolver 解析 Agent Card，
    然后通过 Client.send_message() 发送消息并收集结果。
    """

    def __init__(self, base_url: str = "http://localhost:8000"):
        self._base_url = base_url
        self._clients: Dict[str, Client] = {}
        self._httpx_client: Optional[httpx.AsyncClient] = None

    def _get_httpx_client(self) -> httpx.AsyncClient:
        if self._httpx_client is None:
            self._httpx_client = httpx.AsyncClient(timeout=httpx.Timeout(120.0))
        return self._httpx_client

    async def resolve_agent(self, name: str) -> Client:
        """解析指定 Agent 的 Card 并创建 Client"""
        if name in self._clients:
            return self._clients[name]

        url = f"{self._base_url}/a2a/{name}"
        resolver = A2ACardResolver(
            httpx_client=self._get_httpx_client(),
            base_url=url,
        )
        card = await resolver.get_agent_card()
        client = Client()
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
                    stream_resp = response
                    # 收集 artifact 中的文本
                    if hasattr(stream_resp, 'artifact') and stream_resp.artifact:
                        for part in stream_resp.artifact.parts:
                            if part.text:
                                full_text += part.text
                    # 也检查 message 中的 parts
                    if hasattr(stream_resp, 'message') and stream_resp.message:
                        for part in stream_resp.message.parts:
                            if part.text:
                                full_text += part.text

            return full_text or "[WARN] Agent 返回空结果"

        except Exception as e:
            return f"[ERROR] A2A 调用 {name} Agent 失败: {str(e)}"

    async def close(self) -> None:
        """关闭 HTTP 客户端"""
        if self._httpx_client:
            await self._httpx_client.aclose()
            self._httpx_client = None
        self._clients.clear()
