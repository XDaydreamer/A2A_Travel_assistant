# A2A 智能旅行助手

基于 Google [Agent-to-Agent (A2A)](https://google.github.io/A2A/) 协议的多智能体旅行规划系统。主 Agent 并行调用天气、景点、酒店等子 Agent，最终整合生成完整的旅行计划。

## 架构

```
用户 (Vue 3 SPA)
    │  SSE 流式对话
    ▼
FastAPI (Port 8000)
    │
    ├── /api/*           REST API (会话/聊天/设置/规划)
    │
    └── /a2a/*           A2A Agent 子应用
         │
         ├── /a2a/main/        Main Travel Agent — 编排者
         ├── /a2a/weather/     Weather Expert — 天气查询
         ├── /a2a/attraction/  Attraction Expert — 景点搜索
         ├── /a2a/hotel/       Hotel Expert — 酒店推荐
         └── /a2a/planner/     Travel Planner — JSON 计划生成
```

**数据流**：用户消息 → 意图检测 → (规划模式) Main Agent 并行调用 3 个子 Agent → Planner 整合 → JSON 计划

## 技术栈

| 层 | 技术 |
|---|------|
| Agent 协议 | **Google A2A 1.0** (a2a-sdk) |
| Agent 工具 | **MCP** (高德地图 16 个工具, stdio 传输) |
| LLM | DeepSeek v4-pro (OpenAI 兼容) |
| 后端 | Python 3.13, FastAPI, SQLAlchemy 2.0 |
| 数据库 | PostgreSQL 16 + pgvector + Chroma |
| 知识库 | Tavily 搜索 → DashScope Embedding → Chroma 语义检索 |
| 前端 | Vue 3, TypeScript, Ant Design Vue, 高德 JS API 2.0 |
| 部署 | Docker Compose (PostgreSQL + Backend + Frontend) |

## 快速开始

### 环境准备

```bash
# 1. 克隆项目
git clone <repo-url>
cd Travel_assistant_A2A

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env 填入 API Key
```

### 本地开发

```bash
# 后端
cd backend
uv sync
uv run run.py

# 前端 (新终端)
cd frontend
npm install
npm run dev
```

访问 `http://localhost:5173`

### Docker 部署

```bash
docker compose up -d --build
```

访问 `http://localhost:5173`

## A2A Agent Cards

所有 Agent 通过 A2A 协议自动发现：

```bash
curl http://localhost:8000/a2a/main/.well-known/agent-card.json
curl http://localhost:8000/a2a/weather/.well-known/agent-card.json
curl http://localhost:8000/a2a/attraction/.well-known/agent-card.json
curl http://localhost:8000/a2a/hotel/.well-known/agent-card.json
curl http://localhost:8000/a2a/planner/.well-known/agent-card.json
```

## API 路由

| Method | Path | 说明 |
|--------|------|------|
| GET | `/api/conversations` | 会话列表 |
| POST | `/api/conversations` | 创建会话 |
| DELETE | `/api/conversations/{id}` | 删除会话 |
| POST | `/api/chat/{id}` | SSE 流式对话 |
| POST | `/api/trip/settings/{id}` | 保存旅行设置 |
| GET | `/api/trip/settings/{id}` | 获取旅行设置 |
| POST | `/api/trip/plan/{id}` | 触发规划 |
| GET | `/api/trip/result/{plan_id}` | 获取规划结果 |
| GET | `/api/map/poi` | POI 搜索 |
| GET | `/api/map/weather` | 天气查询 |

## 项目结构

```
├── backend/app/
│   ├── a2a/                  # A2A Agent 层
│   │   ├── main_agent/       # 编排 Agent (对话 + 规划)
│   │   ├── sub_agents/       # 子 Agent (weather/attraction/hotel/planner)
│   │   ├── server_factory.py # A2A 子应用创建
│   │   └── a2a_client.py     # Agent 间 A2A 客户端
│   ├── api/                  # FastAPI 路由
│   ├── services/             # LLM, MCP, 知识库服务
│   ├── db/                   # 数据库 ORM + 引擎
│   ├── models/               # Pydantic 数据模型
│   └── config.py             # 配置管理
├── frontend/src/             # Vue 3 前端
├── docker-compose.yml        # Docker 部署
└── Dockerfile                # 后端镜像
```

## 第三方服务

| 服务 | 用途 |
|------|------|
| DeepSeek API | LLM 对话与规划 |
| 高德地图 MCP | POI 搜索、天气、路线 (16 工具) |
| Unsplash API | 景点图片 |
| Tavily Search | 景点信息搜索 |
| 阿里云 DashScope | text-embedding-v3 (1024维) |
