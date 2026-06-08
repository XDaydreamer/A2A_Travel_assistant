"""FastAPI主应用"""

import sys
import io

# Windows 下强制 UTF-8 输出，解决 emoji 编码问题
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from ..config import get_settings, validate_config, print_config
from ..a2a.server_factory import create_all_a2a_servers
from .routes import trip, poi, map as map_routes, conversations, chat


# 获取配置
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # ── 启动 ──
    print("\n" + "="*60)
    print(f"🚀 {settings.app_name} v{settings.app_version}")
    print("="*60)

    print_config()

    # 初始化数据库
    from ..db.engine import init_db
    try:
        await init_db()
        print("✅ 数据库初始化完成")
    except Exception as e:
        print(f"⚠️  数据库初始化警告: {e}")
        print("   应用仍可启动,但数据库功能不可用")

    # 初始化MCP工具
    from ..services.amap_service import initialize_amap_tools
    await initialize_amap_tools()

    # 验证配置
    try:
        validate_config()
        print("✅ 配置验证通过")
    except ValueError as e:
        print(f"\n❌ 配置验证失败:\n{e}")
        print("\n请检查.env文件并确保所有必要的配置项都已设置")
        raise

    # 创建并挂载 A2A Agent 子应用
    print("\n🔗 初始化 A2A Agent 系统...")
    try:
        a2a_servers = create_all_a2a_servers()
        for name, sub_app in a2a_servers.items():
            app.mount(f"/a2a/{name}", sub_app)
            print(f"   ✅ A2A/{name} Agent 已挂载 → /a2a/{name}/")
        print(f"   📋 共注册 {len(a2a_servers)} 个 A2A Agent")
    except Exception as e:
        print(f"   ⚠️  A2A Agent 初始化警告: {e}")

    print("\n" + "="*60)
    print("📚 API文档: http://localhost:8000/docs")
    print("📖 ReDoc文档: http://localhost:8000/redoc")
    print("🤖 A2A Agent: http://localhost:8000/a2a/main/.well-known/agent-card.json")
    print("="*60 + "\n")

    yield

    # ── 关闭 ──
    from ..services.amap_service import shutdown_amap_tools
    await shutdown_amap_tools()

    # 关闭数据库引擎
    from ..db.engine import get_engine
    engine = get_engine()
    if engine:
        await engine.dispose()

    print("\n" + "="*60)
    print("👋 应用正在关闭...")
    print("="*60 + "\n")


# 创建FastAPI应用
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="基于LangGraph框架的智能旅行规划助手API — 支持多轮对话、知识库检索、流式响应",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.get_cors_origins_list(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(trip.router, prefix="/api")
app.include_router(poi.router, prefix="/api")
app.include_router(map_routes.router, prefix="/api")
app.include_router(conversations.router, prefix="/api")
app.include_router(chat.router, prefix="/api")


@app.get("/")
async def root():
    """根路径"""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "status": "running",
        "docs": "/docs",
        "redoc": "/redoc",
    }


@app.get("/health")
async def health():
    """健康检查"""
    return {
        "status": "healthy",
        "service": settings.app_name,
        "version": settings.app_version,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.api.main:app",
        host=settings.host,
        port=settings.port,
        reload=True,
    )
