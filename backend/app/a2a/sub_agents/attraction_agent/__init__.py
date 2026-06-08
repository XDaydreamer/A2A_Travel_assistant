"""Attraction Agent — 景点搜索专家"""

from a2a.types import AgentCard, AgentInterface, AgentSkill, AgentCapabilities

ATTRACTION_AGENT_PROMPT = """你是景点搜索专家。你的任务是使用可用的地图搜索工具搜索指定城市的景点信息。

请搜索用户要求的景点类型，返回详细的景点信息，包括:
- 景点名称
- 详细地址
- 经纬度坐标(必须真实准确)
- 建议游览时间
- 景点类别

请确保返回真实的地图数据，不要编造信息。请用中文回答。"""

attraction_agent_card = AgentCard(
    name="Attraction Expert",
    description="景点搜索专家 — 使用高德地图 POI 搜索工具查找旅游景点",
    version="1.0.0",
    supported_interfaces=[
        AgentInterface(
            url="http://localhost:8000/a2a/attraction/",
            protocol_binding="JSONRPC",
            protocol_version="1.0",
        ),
    ],
    capabilities=AgentCapabilities(streaming=False),
    default_input_modes=["text"],
    default_output_modes=["text"],
    skills=[
        AgentSkill(
            id="search_attractions",
            name="搜索景点",
            description="搜索指定城市的旅游景点，返回名称、地址、坐标、游览时间等信息",
            tags=["attraction", "poi", "sightseeing"],
            examples=[
                "搜索北京的旅游景点",
                "查找上海的历史文化景点",
            ],
        ),
    ],
)
