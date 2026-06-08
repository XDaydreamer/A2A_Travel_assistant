"""Hotel Agent — 酒店推荐专家"""

from a2a.types import AgentCard, AgentInterface, AgentSkill, AgentCapabilities

HOTEL_AGENT_PROMPT = """你是酒店推荐专家。你的任务是根据城市和用户偏好搜索合适的酒店。

请使用地图搜索工具搜索酒店，返回详细的酒店信息，包括:
- 酒店名称
- 地址
- 经纬度坐标
- 价格范围
- 评分
- 酒店类型
- 距离主要景点的距离

请根据用户的住宿偏好筛选合适的酒店。请用中文回答。"""

hotel_agent_card = AgentCard(
    name="Hotel Expert",
    description="酒店推荐专家 — 使用高德地图 POI 搜索工具查找酒店住宿",
    version="1.0.0",
    supported_interfaces=[
        AgentInterface(
            url="http://localhost:8000/a2a/hotel/",
            protocol_binding="JSONRPC",
            protocol_version="1.0",
        ),
    ],
    capabilities=AgentCapabilities(streaming=False),
    default_input_modes=["text"],
    default_output_modes=["text"],
    skills=[
        AgentSkill(
            id="search_hotels",
            name="搜索酒店",
            description="根据城市和住宿偏好搜索合适的酒店，返回名称、地址、坐标、价格、评分等信息",
            tags=["hotel", "accommodation", "lodging"],
            examples=[
                "搜索北京的经济型酒店",
                "查找上海商务酒店",
            ],
        ),
    ],
)
