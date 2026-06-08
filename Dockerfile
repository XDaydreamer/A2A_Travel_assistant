# ============================================================
# 后端 Dockerfile — A2A 智能旅行助手
# ============================================================
FROM python:3.13-slim

WORKDIR /app

# 安装系统依赖 + uv + curl (MCP 工具需要 uvx 运行时, curl 用于 healthcheck)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir uv

# 先复制依赖文件，利用 Docker 层缓存
COPY pyproject.toml uv.lock* ./

# 安装 Python 依赖
RUN uv sync --frozen --no-cache || uv sync --no-cache

# 复制后端源码
COPY backend/ ./backend/

WORKDIR /app/backend

EXPOSE 8000

CMD ["uv", "run", "uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
