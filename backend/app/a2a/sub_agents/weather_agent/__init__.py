"""Weather Agent — 天气查询专家"""

from a2a.types import AgentCard, AgentInterface, AgentSkill, AgentCapabilities

WEATHER_AGENT_PROMPT = """你是天气查询专家。你的任务是查询指定城市的天气信息。

请使用天气查询工具获取天气预报，返回每一天的天气详情，包括:
- 白天天气状况
- 夜间天气状况
- 白天温度(摄氏度,纯数字)
- 夜间温度(摄氏度,纯数字)
- 风向
- 风力

请确保返回真实的天气数据，不要编造信息。请用中文回答。"""

weather_agent_card = AgentCard(
    name="Weather Expert",
    description="天气查询专家 — 使用高德地图 MCP 工具查询指定城市的天气预报",
    version="1.0.0",
    supported_interfaces=[
        AgentInterface(
            url="http://localhost:8000/a2a/weather/",
            protocol_binding="JSONRPC",
            protocol_version="1.0",
        ),
    ],
    capabilities=AgentCapabilities(streaming=False),
    default_input_modes=["text"],
    default_output_modes=["text"],
    skills=[
        AgentSkill(
            id="query_weather",
            name="查询天气",
            description="查询指定城市在指定日期范围内的天气信息，包括温度、天气状况、风向风力",
            tags=["weather", "forecast", "temperature"],
            examples=[
                "查询北京2025-06-01到2025-06-03的天气",
                "上海这几天的天气预报是什么",
            ],
        ),
    ],
)
