"""Hotel Agent executor"""

from ..base import BaseSubAgentExecutor
from . import HOTEL_AGENT_PROMPT


class HotelAgentExecutor(BaseSubAgentExecutor):
    """酒店搜索 Agent — 使用 maps_text_search (限定酒店类)"""

    system_prompt = HOTEL_AGENT_PROMPT
    tool_names = ["maps_text_search", "maps_search_detail", "maps_around_search"]
