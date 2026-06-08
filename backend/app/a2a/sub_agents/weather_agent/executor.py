"""Weather Agent executor"""

from ..base import BaseSubAgentExecutor
from . import WEATHER_AGENT_PROMPT


class WeatherAgentExecutor(BaseSubAgentExecutor):
    """天气查询 Agent — 仅使用 maps_weather 工具"""

    system_prompt = WEATHER_AGENT_PROMPT
    tool_names = ["maps_weather"]
