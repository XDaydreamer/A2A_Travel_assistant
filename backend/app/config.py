"""配置管理模块"""

import os
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

# 加载环境变量 — 从多个路径加载（优先级: 环境变量 > 项目根 .env > backend/.env）
load_dotenv()

# 加载 backend/.env
backend_env = Path(__file__).parent.parent / ".env"
if backend_env.exists():
    load_dotenv(backend_env, override=False)

# 然后尝试加载项目根目录的.env (backend/../)
project_root_env = Path(__file__).parent.parent.parent / ".env"
if project_root_env.exists():
    load_dotenv(project_root_env, override=False)


class Settings(BaseSettings):
    """应用配置"""

    # 应用基本配置
    app_name: str = "A2A智能旅行助手"
    app_version: str = "1.0.0"
    debug: bool = False

    # 服务器配置
    host: str = "0.0.0.0"
    port: int = 8000

    # CORS配置
    cors_origins: str = "http://localhost:5173,http://localhost:5174,http://localhost:3000,http://127.0.0.1:5173,http://127.0.0.1:5174,http://127.0.0.1:3000"

    # ── 数据库配置 ──
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "travel_assistant"
    db_user: str = "postgres"
    db_password: str = ""

    # ── 高德地图API配置 ──
    amap_api_key: str = ""

    # ── Unsplash API配置 ──
    unsplash_access_key: str = ""
    unsplash_secret_key: str = ""

    # ── LLM配置 (ChatOpenAI / DeepSeek) ──
    llm_api_key: str = ""
    llm_base_url: str = "https://api.deepseek.com"
    llm_model_id: str = "deepseek-v4-pro"
    llm_temperature: float = 0.0
    llm_timeout: int = 60
    llm_max_retries: int = 2

    # ── Tavily Search 配置 ──
    tavily_api_key: str = ""

    # ── 阿里云 DashScope Embedding 配置 ──
    dashscope_api_key: str = ""
    embedding_model: str = "text-embedding-v3"
    embedding_dim: int = 1024
    embedding_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"

    # ── Chroma 向量数据库配置 ──
    chroma_persist_dir: str = "./chroma_data"

    # ── 日志配置 ──
    log_level: str = "INFO"

    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"

    def get_cors_origins_list(self) -> List[str]:
        """获取CORS origins列表"""
        return [origin.strip() for origin in self.cors_origins.split(',')]

    @property
    def database_url(self) -> str:
        """同步数据库连接URL"""
        return (
            f"postgresql://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    @property
    def async_database_url(self) -> str:
        """异步数据库连接URL"""
        return (
            f"postgresql+asyncpg://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )


settings = Settings()


def get_settings() -> Settings:
    """获取配置实例"""
    return settings


def validate_config():
    """验证配置是否完整"""
    errors = []
    warnings = []

    if not settings.amap_api_key:
        warnings.append("AMAP_API_KEY未配置,MCP工具和 Agent 功能无法使用")

    llm_key = os.getenv("LLM_API_KEY") or settings.llm_api_key
    if not llm_key:
        warnings.append("LLM_API_KEY未配置,LLM功能无法使用")

    if not settings.db_password:
        warnings.append("DB_PASSWORD未配置,数据库功能无法使用")

    if not settings.tavily_api_key:
        warnings.append("TAVILY_API_KEY未配置,知识库搜索功能无法使用")

    if not settings.dashscope_api_key:
        warnings.append("DASHSCOPE_API_KEY未配置,Embedding功能无法使用")

    if warnings:
        print("\n⚠️  配置警告:")
        for w in warnings:
            print(f"  - {w}")

    return True


def print_config():
    """打印当前配置(隐藏敏感信息)"""
    print(f"应用名称: {settings.app_name}")
    print(f"版本: {settings.app_version}")
    print(f"服务器: {settings.host}:{settings.port}")
    print(f"高德地图API Key: {'已配置' if settings.amap_api_key else '未配置'}")
    print(f"数据库: {settings.db_host}:{settings.db_port}/{settings.db_name}")
    print(f"数据库密码: {'已配置' if settings.db_password else '未配置'}")

    llm_key = os.getenv("LLM_API_KEY") or settings.llm_api_key
    llm_url = os.getenv("LLM_BASE_URL") or settings.llm_base_url
    llm_model = os.getenv("LLM_MODEL_ID") or settings.llm_model_id

    print(f"LLM API Key: {'已配置' if llm_key else '未配置'}")
    print(f"LLM Base URL: {llm_url}")
    print(f"LLM Model: {llm_model}")
    print(f"Tavily API Key: {'已配置' if settings.tavily_api_key else '未配置'}")
    print(f"DashScope API Key: {'已配置' if settings.dashscope_api_key else '未配置'}")
    print(f"Embedding Model: {settings.embedding_model}")
    print(f"日志级别: {settings.log_level}")
