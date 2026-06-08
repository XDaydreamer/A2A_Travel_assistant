"""A2A Server Factory — 创建所有 Agent 的 Starlette 子应用。"""

from starlette.routing import Router, Mount
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from a2a.server.routes import create_jsonrpc_routes, create_agent_card_routes

from .main_agent.card import main_agent_card
from .main_agent.executor import MainAgentExecutor
from .sub_agents.weather_agent import weather_agent_card
from .sub_agents.weather_agent.executor import WeatherAgentExecutor
from .sub_agents.attraction_agent import attraction_agent_card
from .sub_agents.attraction_agent.executor import AttractionAgentExecutor
from .sub_agents.hotel_agent import hotel_agent_card
from .sub_agents.hotel_agent.executor import HotelAgentExecutor
from .sub_agents.planner_agent import planner_agent_card
from .sub_agents.planner_agent.executor import PlannerAgentExecutor


def _build_agent_app(agent_card, executor, rpc_url: str = "/") -> Router:
    """为一个 Agent 构建 Starlette Router 子应用。

    包含:
    - Agent Card 路由 (/.well-known/agent-card.json)
    - JSON-RPC 路由 (/)
    """
    task_store = InMemoryTaskStore()
    request_handler = DefaultRequestHandler(
        agent_executor=executor,
        task_store=task_store,
        agent_card=agent_card,
    )

    # 构建路由
    card_routes = create_agent_card_routes(
        agent_card=agent_card,
        card_url="/.well-known/agent-card.json",
    )
    jsonrpc_routes = create_jsonrpc_routes(
        request_handler=request_handler,
        rpc_url=rpc_url,
    )

    router = Router()
    router.routes.extend(card_routes)
    router.routes.extend(jsonrpc_routes)
    return router


def create_all_a2a_servers() -> dict:
    """创建所有 5 个 A2A Agent 的 Starlette 子应用。

    Returns:
        dict: {"main": Router, "weather": Router, "attraction": Router,
               "hotel": Router, "planner": Router}
    """
    servers = {}

    # Main Agent
    servers["main"] = _build_agent_app(main_agent_card, MainAgentExecutor())

    # Weather Agent
    servers["weather"] = _build_agent_app(weather_agent_card, WeatherAgentExecutor())

    # Attraction Agent
    servers["attraction"] = _build_agent_app(attraction_agent_card, AttractionAgentExecutor())

    # Hotel Agent
    servers["hotel"] = _build_agent_app(hotel_agent_card, HotelAgentExecutor())

    # Planner Agent
    servers["planner"] = _build_agent_app(planner_agent_card, PlannerAgentExecutor())

    return servers
