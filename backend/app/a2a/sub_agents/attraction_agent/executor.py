"""Attraction Agent executor"""

from ..base import BaseSubAgentExecutor
from . import ATTRACTION_AGENT_PROMPT


class AttractionAgentExecutor(BaseSubAgentExecutor):
    """景点搜索 Agent — 使用 maps_text_search + maps_search_detail"""

    system_prompt = ATTRACTION_AGENT_PROMPT
    tool_names = ["maps_text_search", "maps_search_detail", "maps_around_search"]
