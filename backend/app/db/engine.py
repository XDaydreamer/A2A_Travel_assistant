"""数据库引擎与会话管理"""

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy import text
from ..config import get_settings

_engine = None
_session_factory = None


def get_engine():
    """获取数据库引擎（单例）"""
    global _engine
    if _engine is None:
        settings = get_settings()
        database_url = (
            f"postgresql+asyncpg://{settings.db_user}:{settings.db_password}"
            f"@{settings.db_host}:{settings.db_port}/{settings.db_name}"
        )
        _engine = create_async_engine(
            database_url,
            echo=settings.debug,
            pool_size=10,
            max_overflow=20,
            pool_pre_ping=True,
        )
    return _engine


def get_session_factory():
    """获取会话工厂（单例）"""
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            get_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
        )
    return _session_factory


async def get_session():
    """获取数据库会话（依赖注入用）"""
    factory = get_session_factory()
    async with factory() as session:
        try:
            yield session
        finally:
            await session.close()


async def init_db():
    """初始化数据库：创建表和触发器"""
    from .models import Base

    engine = get_engine()

    async with engine.begin() as conn:
        # 创建扩展
        await conn.execute(text('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"'))

        # 使用 SQLAlchemy ORM 创建表（比手动 SQL 更可靠）
        await conn.run_sync(Base.metadata.create_all)

        # 手动创建触发器函数（使用 $$ 无法在 split-by-semicolon 场景中使用）
        trigger_func_sql = """
        CREATE OR REPLACE FUNCTION update_updated_at_column()
        RETURNS TRIGGER AS $func$
        BEGIN
            NEW.updated_at = NOW();
            RETURN NEW;
        END;
        $func$ LANGUAGE plpgsql;
        """
        try:
            await conn.execute(text(trigger_func_sql))
        except Exception:
            pass  # 函数可能已存在

        # 创建触发器
        triggers = [
            (
                "update_conversations_updated_at",
                "conversations",
            ),
            (
                "update_trip_plans_updated_at",
                "trip_plans",
            ),
        ]
        for trigger_name, table_name in triggers:
            try:
                await conn.execute(text(
                    f"CREATE TRIGGER {trigger_name} "
                    f"BEFORE UPDATE ON {table_name} "
                    f"FOR EACH ROW EXECUTE FUNCTION update_updated_at_column()"
                ))
            except Exception:
                pass  # 触发器可能已存在

    print("数据库初始化完成")
