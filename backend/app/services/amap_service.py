"""高德地图MCP服务 - langchain-mcp-adapters based"""

import asyncio
from typing import List, Dict, Any, Optional
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_core.tools import BaseTool
from ..config import get_settings
from ..models.schemas import Location, POIInfo, WeatherInfo

_client: MultiServerMCPClient | None = None
_tools: list[BaseTool] = []
_tool_lock = asyncio.Lock()


async def initialize_amap_tools() -> list[BaseTool]:
    """初始化MCP工具连接(应用启动时调用)"""
    global _client, _tools

    settings = get_settings()

    if not settings.amap_api_key:
        print("⚠️  高德地图API Key未配置,跳过MCP工具初始化")
        return []

    try:
        _client = MultiServerMCPClient({
            "amap": {
                "command": "uvx",
                "args": ["amap-mcp-server"],
                "env": {"AMAP_MAPS_API_KEY": settings.amap_api_key},
                "transport": "stdio",
            }
        })

        # get_tools() 是异步的但 client 不是 context manager
        _tools = await _client.get_tools()

        print(f"✅ 高德地图MCP工具初始化成功")
        print(f"   工具数量: {len(_tools)}")
        for tool in _tools[:5]:
            print(f"     - {tool.name}")
        if len(_tools) > 5:
            print(f"     ... 还有 {len(_tools) - 5} 个工具")

        return _tools

    except Exception as e:
        print(f"❌ MCP工具初始化失败: {str(e)}")
        _tools = []
        return []


async def shutdown_amap_tools():
    """关闭MCP工具连接(应用关闭时调用)"""
    global _client, _tools
    _tools = []
    if _client is not None:
        try:
            await _client.close()
        except Exception:
            pass
    _client = None
    print("👋 MCP工具已关闭")


def get_amap_tools() -> list[BaseTool]:
    """获取当前已加载的MCP工具列表"""
    return _tools


class AmapService:
    """高德地图服务封装类(保持与旧API兼容)"""

    def __init__(self):
        pass

    def _get_tool_by_name(self, name: str) -> Optional[BaseTool]:
        for tool in _tools:
            if tool.name == name:
                return tool
        return None

    def search_poi(self, keywords: str, city: str, citylimit: bool = True) -> List[POIInfo]:
        """搜索POI"""
        try:
            tool = self._get_tool_by_name("maps_text_search")
            if not tool:
                print("⚠️  maps_text_search工具不可用")
                return []

            result = tool.invoke({
                "keywords": keywords,
                "city": city,
                "citylimit": str(citylimit).lower()
            })
            print(f"POI搜索结果: {str(result)[:200]}...")
            return []

        except Exception as e:
            print(f"❌ POI搜索失败: {str(e)}")
            return []

    def get_weather(self, city: str) -> List[WeatherInfo]:
        """查询天气"""
        try:
            tool = self._get_tool_by_name("maps_weather")
            if not tool:
                print("⚠️  maps_weather工具不可用")
                return []

            result = tool.invoke({"city": city})
            print(f"天气查询结果: {str(result)[:200]}...")
            return []

        except Exception as e:
            print(f"❌ 天气查询失败: {str(e)}")
            return []

    def plan_route(
        self,
        origin_address: str,
        destination_address: str,
        origin_city: Optional[str] = None,
        destination_city: Optional[str] = None,
        route_type: str = "walking"
    ) -> Dict[str, Any]:
        """规划路线"""
        try:
            tool_map = {
                "walking": "maps_direction_walking_by_address",
                "driving": "maps_direction_driving_by_address",
                "transit": "maps_direction_transit_integrated_by_address"
            }
            tool_name = tool_map.get(route_type, "maps_direction_walking_by_address")
            tool = self._get_tool_by_name(tool_name)

            if not tool:
                print(f"⚠️  {tool_name}工具不可用")
                return {}

            arguments = {
                "origin_address": origin_address,
                "destination_address": destination_address
            }
            if origin_city:
                arguments["origin_city"] = origin_city
            if destination_city:
                arguments["destination_city"] = destination_city

            result = tool.invoke(arguments)
            print(f"路线规划结果: {str(result)[:200]}...")
            return {}

        except Exception as e:
            print(f"❌ 路线规划失败: {str(e)}")
            return {}

    def geocode(self, address: str, city: Optional[str] = None) -> Optional[Location]:
        """地理编码(地址转坐标)"""
        try:
            tool = self._get_tool_by_name("maps_geo")
            if not tool:
                print("⚠️  maps_geo工具不可用")
                return None

            arguments = {"address": address}
            if city:
                arguments["city"] = city

            result = tool.invoke(arguments)
            print(f"地理编码结果: {str(result)[:200]}...")
            return None

        except Exception as e:
            print(f"❌ 地理编码失败: {str(e)}")
            return None

    def get_poi_detail(self, poi_id: str) -> Dict[str, Any]:
        """获取POI详情"""
        try:
            tool = self._get_tool_by_name("maps_search_detail")
            if not tool:
                print("⚠️  maps_search_detail工具不可用")
                return {}

            result = tool.invoke({"id": poi_id})
            print(f"POI详情结果: {str(result)[:200]}...")

            import json
            import re
            result_str = str(result)
            json_match = re.search(r'\{.*\}', result_str, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())

            return {"raw": result_str}

        except Exception as e:
            print(f"❌ 获取POI详情失败: {str(e)}")
            return {}


_amap_service = None


def get_amap_service() -> AmapService:
    """获取高德地图服务实例(单例模式)"""
    global _amap_service
    if _amap_service is None:
        _amap_service = AmapService()
    return _amap_service
