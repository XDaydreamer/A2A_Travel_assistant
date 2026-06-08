"""A2A Agent 层 — 基于 Google A2A 协议的多智能体旅行规划系统

架构:
- Main Agent     (编排者 + A2A Client) → 对话、意图检测、并行调用子Agent
- Weather Agent  (A2A Server)           → 天气查询 (maps_weather)
- Attraction Agent (A2A Server)         → 景点搜索 (maps_text_search 等)
- Hotel Agent    (A2A Server)           → 酒店搜索 (maps_text_search)
- Planner Agent  (A2A Server)           → 纯 LLM 生成 JSON 计划

所有 Agent 运行在同一 FastAPI 进程中，通过 localhost HTTP + A2A 协议通信。
"""

from .server_factory import create_all_a2a_servers

__all__ = ["create_all_a2a_servers"]
