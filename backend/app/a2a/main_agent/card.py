"""Main Agent Card"""

from a2a.types import AgentCard, AgentInterface, AgentSkill, AgentCapabilities

main_agent_card = AgentCard(
    name="Travel Assistant",
    description=(
        "HelloAgents 智能旅行助手 — 编排旅游规划全流程："
        "多轮对话收集需求，并行调度天气/景点/酒店专家查询，整合生成完整旅行计划"
    ),
    version="1.0.0",
    supported_interfaces=[
        AgentInterface(
            url="http://localhost:8000/a2a/main/",
            protocol_binding="JSONRPC",
            protocol_version="1.0",
        ),
    ],
    capabilities=AgentCapabilities(streaming=True),
    default_input_modes=["text"],
    default_output_modes=["text"],
    skills=[
        AgentSkill(
            id="chat",
            name="对话",
            description="多轮对话：回答旅行问题、推荐目的地、提供旅行建议",
            tags=["chat", "conversation", "travel"],
            examples=[
                "推荐一些北京的旅游景点",
                "我想去上海旅游，有什么建议吗？",
            ],
        ),
        AgentSkill(
            id="plan_trip",
            name="规划旅行",
            description="编排旅行规划流程：收集用户需求，调用专家Agent搜索景点/天气/酒店，生成完整旅行计划",
            tags=["plan", "orchestration", "trip"],
            examples=[
                "帮我规划一个北京三日游",
                "我想去杭州度周末，帮我安排一下",
            ],
        ),
    ],
)
