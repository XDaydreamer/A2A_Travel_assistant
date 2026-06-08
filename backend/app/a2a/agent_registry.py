"""Agent 注册表 — 持有所有 Agent executor 和服务引用。

每个 agent 在创建时注册自己，方便其他模块获取引用。
"""

from typing import Dict, Any

# 所有已注册的 agent executor 实例
_registry: Dict[str, Any] = {}


def register_agent(name: str, executor: Any) -> None:
    """注册一个 agent executor"""
    _registry[name] = executor


def get_agent(name: str) -> Any:
    """获取已注册的 agent executor"""
    return _registry.get(name)


def get_all_agents() -> Dict[str, Any]:
    """获取所有已注册的 agent"""
    return _registry.copy()


def clear_registry() -> None:
    """清空注册表 (用于测试)"""
    _registry.clear()
