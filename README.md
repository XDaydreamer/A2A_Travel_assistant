# HelloAgents 智能旅行助手

基于 Google [Agent-to-Agent (A2A)](https://google.github.io/A2A/) 协议构建的**多智能体旅行规划系统**。

> **核心能力**：一个主 Agent 与用户多轮对话收集旅行需求，检测到规划意图后，并行调度天气、景点、酒店三个子 Agent，最后将结果交给 Planner 整合为结构化的 JSON 旅行计划。

## 架构

```
┌─────────────────────────────────────────────────────────────┐
│                   用户 (Vue 3 SPA)                           │
│              http://localhost:5173                          │
└─────────────┬───────────────────────────────────────────────┘
              │  SSE 流式对话 / REST API
              ▼
┌─────────────────────────────────────────────────────────────┐
│               FastAPI Server (Port 8000)                     │
│                                                              │
│  ┌──────────────────────┐   ┌──────────────────────────┐   │
│  │   /api/*  REST API    │   │  /a2a/*  A2A Agent 子应用  │   │
│  │                       │   │                            │   │
│  │  /chat/{id}  SSE 对话 │   │  /a2a/main/    编排者     │   │
│  │  /trip/settings  设置 │   │  /a2a/weather/  天气查询  │   │
│  │  /trip/result   结果 │   │  /a2a/attraction/ 景点搜索 │   │
│  │  /conversations 会话 │   │  /a2a/hotel/     酒店推荐  │   │
│  └──────────────────────┘   │  /a2a/planner/   行程生成  │   │
│                              └──────────────────────────┘   │
│                                                              │
│  ┌─────────────────────────────────────────────────────────┐ │
│  │  服务层                                                  │ │
│  │  LLM Service  │  AMap MCP  │  Knowledge  │  Unsplash    │ │
│  │  DeepSeek      │  高德 16工具│  Chroma+嵌入│  景点图片    │ │
│  └─────────────────────────────────────────────────────────┘ │
│                                                              │
│  ┌─────────────────────────────────────────────────────────┐ │
│  │  数据层: PostgreSQL 16 + pgvector + Chroma               │ │
│  └─────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

**数据流**：用户消息 → Main Agent 意图检测 → `chat`（LLM 流式对话）/ `start_planning`（并行调 3 个子 Agent → Planner 整合 → 存 DB → 前端跳转结果页）

## 技术栈

| 层级 | 技术选型 | 说明 |
|------|---------|------|
| **多智能体协议** | Google A2A 1.0 (a2a-sdk) | Agent 间标准通信协议，自动发现(Agent Card)、JSON-RPC 传输 |
| **工具调用** | MCP (Model Context Protocol) | 高德地图 16 个工具，stdio 传输，langchain-mcp-adapters 对接 |
| **大语言模型** | DeepSeek v4-pro | OpenAI 兼容 API，通过 langchain-openai 调用 |
| **后端框架** | Python 3.13 + FastAPI | 异步高性能，挂载 5 个 A2A Agent 子应用 |
| **数据库** | PostgreSQL 16 + pgvector | ORM: SQLAlchemy 2.0 async；向量: pgvector 扩展 |
| **向量检索** | Chroma | 知识库语义检索，DashScope text-embedding-v3 (1024维) |
| **前端** | Vue 3 + TypeScript | Composition API，Ant Design Vue 组件库 |
| **地图** | 高德 JS API 2.0 | 前端地图交互，AMapLoader 按需加载 |
| **部署** | Docker Compose | db + backend + frontend 三容器编排 |

## 快速开始

### 1. 环境准备

```bash
# 克隆项目
git clone <repo-url>
cd Travel_assistant_A2A

# 配置环境变量
cp .env.example .env
# 编辑 .env，至少填入以下 API Key：
#   LLM_API_KEY        DeepSeek API Key（必需）
#   AMAP_API_KEY       高德地图 API Key（必需）
#   TAVILY_API_KEY     Tavily 搜索 Key（可选）
#   DASHSCOPE_API_KEY  阿里云 DashScope Key（可选）
```

### 2. 本地开发

```bash
# ── 后端 ──
cd backend
uv sync
uv run run.py

# ── 前端（新终端）──
cd frontend
npm install
npm run dev
```

访问 `http://localhost:5173`

### 3. Docker 部署

```bash
# 确保 .env 文件已配置
docker compose up -d --build
```

访问 `http://localhost:5173`

## 项目结构

```
Travel_assistant_A2A/
│
├── backend/                          # Python 后端
│   ├── app/
│   │   ├── a2a/                      # ⭐ A2A 多智能体层
│   │   │   ├── main_agent/           # 主 Agent（编排者）
│   │   │   │   ├── card.py           #   Agent Card 定义
│   │   │   │   ├── executor.py       #   核心：意图检测 + 对话/规划执行
│   │   │   │   └── prompts.py        #   System prompts
│   │   │   ├── sub_agents/           # 4 个子 Agent
│   │   │   │   ├── base.py           #   共享基类（ReAct 循环 + MCP 工具过滤）
│   │   │   │   ├── weather_agent/    #   天气查询（maps_weather）
│   │   │   │   ├── attraction_agent/ #   景点搜索（text_search + detail）
│   │   │   │   ├── hotel_agent/      #   酒店推荐（text_search + detail）
│   │   │   │   └── planner_agent/    #   行程生成（纯 LLM，整合 JSON）
│   │   │   ├── a2a_client.py         #   子 Agent 调用客户端（create_client）
│   │   │   ├── agent_registry.py     #   Agent 实例注册表
│   │   │   └── server_factory.py     #   A2A 子应用工厂（5 个 Router）
│   │   │
│   │   ├── api/                      # FastAPI REST 路由
│   │   │   ├── main.py               #   应用入口，挂载 A2A 子应用 & 路由
│   │   │   └── routes/
│   │   │       ├── chat.py           #   SSE 流式对话 & 规划触发
│   │   │       ├── conversations.py   #   会话 CRUD
│   │   │       ├── trip.py           #   旅行设置 & 规划结果 API
│   │   │       ├── map.py & poi.py   #   地图 / POI 查询
│   │   │
│   │   ├── services/                 # 服务层
│   │   │   ├── llm_service.py        #   LLM 单例（langchain-openai）
│   │   │   ├── amap_service.py       #   高德 MCP 工具管理（16 工具）
│   │   │   ├── knowledge_service.py  #   Tavily + Chroma 知识库检索
│   │   │   └── unsplash_service.py   #   景点图片服务
│   │   │
│   │   ├── db/                       # 数据层
│   │   │   ├── engine.py             #   数据库引擎 & 初始化
│   │   │   └── models.py             #   ORM 模型（Conversation, Message, TripSetting, TripPlan）
│   │   │
│   │   ├── models/schemas.py         # Pydantic 数据模型（请求/响应/实体）
│   │   └── config.py                 # 配置管理（pydantic-settings）
│   │
│   ├── run.py                        # 启动脚本
│   └── pyproject.toml
│
├── frontend/                         # Vue 3 前端
│   ├── src/
│   │   ├── views/
│   │   │   ├── ChatLayout.vue        #   主布局（侧边栏 + 聊天区）
│   │   │   ├── ChatMain.vue          #   聊天主界面（SSE 流式）
│   │   │   ├── PlanSetup.vue         #   旅行规划表单
│   │   │   ├── PlanResult.vue        #   ⭐ 规划结果展示页（地图 + 行程 + 预算）
│   │   │   ├── Home.vue & Result.vue #   首页 & 旧结果页
│   │   ├── components/
│   │   │   ├── ChatBubble.vue        #   聊天气泡
│   │   │   ├── ChatInput.vue         #   输入框
│   │   │   ├── ChatWidget.vue        #   悬浮聊天小窗（PlanResult 页复用）
│   │   │   └── SessionSidebar.vue    #   会话侧边栏
│   │   ├── services/api.ts           #   API 封装（axios + SSE fetch）
│   │   ├── types/index.ts            #   TypeScript 类型定义
│   │   └── main.ts                   #   入口（Vue Router 路由注册）
│   └── vite.config.ts
│
├── docker-compose.yml                # Docker 三容器编排
├── Dockerfile                        # 后端镜像
├── .env.example                      # 环境变量模板
└── README.md
```

## 核心设计

### 5 个 A2A Agent

| Agent | 路径 | 角色 | 工具 / 能力 |
|-------|------|------|------------|
| **Travel Assistant** (Main) | `/a2a/main/` | 编排者：对话管理 + 意图检测 + 并行调度 + 流程编排 | LLM 对话、意图识别、追问信息、触发规划 |
| **Weather Expert** | `/a2a/weather/` | 天气查询专家 | `maps_weather`（高德 MCP 天气接口） |
| **Attraction Expert** | `/a2a/attraction/` | 景点搜索专家 | `maps_text_search` + `maps_search_detail` + `maps_around_search` |
| **Hotel Expert** | `/a2a/hotel/` | 酒店推荐专家 | `maps_text_search` + `maps_search_detail` + `maps_around_search` |
| **Travel Planner** | `/a2a/planner/` | 行程生成专家（纯 LLM） | 整合前三方信息 → JSON 旅行计划 |

### A2A 协议通信

每个 Agent 通过 **Agent Card** 声明自己的能力和接口，客户端通过 `create_client(url)` 自动发现并建立连接：

```python
# Agent 间调用（同进程 HTTP）
client = await create_client("http://localhost:8000/a2a/weather")
async for response in client.send_message(request):
    text = response.artifact_update.artifact.parts[0].text  # 流式
    # 或
    text = response.task.artifacts[0].parts[0].text         # 非流式
```

所有 Agent Card 可通过标准路径访问：
```bash
curl http://localhost:8000/a2a/main/.well-known/agent-card.json
```

### MCP 工具集成

高德地图通过 MCP (Model Context Protocol) 以 **stdio 传输**方式暴露 16 个工具。子 Agent 通过 `langchain-mcp-adapters` 加载工具，LLM 自动决策调用哪些工具：

```
子 Agent (BaseSubAgentExecutor)
    │
    ├── LLM 绑定工具列表（ReAct 循环）
    │   llm.bind_tools(tools)
    │
    ├── 工具过滤（每个子 Agent 只暴露相关工具）
    │   Weather:   [maps_weather]
    │   Attraction: [maps_text_search, maps_search_detail, maps_around_search]
    │   Hotel:     [maps_text_search, maps_search_detail, maps_around_search]
    │   Planner:   无（纯 LLM）
    │
    └── MCP Client (stdio 传输)
        └── amap-mcp-server (uvx 启动)
```

### 主 Agent 编排流程

```
用户发送消息
    │
    ▼
MainAgentExecutor.execute()
    │
    ├── _extract_user_message()     从 A2A RequestContext 提取文本
    ├── _extract_metadata()         提取旅行设置 & 聊天历史
    │
    ├── _detect_intent()            意图检测
    │   ├── force_planning → start_planning
    │   ├── 确认关键词 + 有设置 → start_planning
    │   ├── 重新规划关键词 → replan
    │   └── 默认 → normal_chat
    │
    ├── _handle_chat()              普通对话
    │   └── LLM 流式生成 → SSE token 推送
    │
    └── _handle_planning()          旅行规划
        │
        ├── 并行调用 3 个子 Agent（asyncio.gather）
        │   weather(城市+日期)
        │   attraction(城市+偏好)
        │   hotel(城市+住宿偏好)
        │
        ├── 汇总结果 → 构建 planner 查询
        │
        ├── 调用 planner Agent → 生成 JSON
        │
        └── 验证 TripPlan schema → 存 DB → 发 plan_ready 事件
```

### 前端路由 & 页面

| 路由 | 页面 | 说明 |
|------|------|------|
| `/` | ChatLayout | 主页面：会话侧边栏 + 聊天区 |
| `/plan-setup?conversation_id=` | PlanSetup | 填写旅行偏好表单 |
| `/plan-result/:planId` | PlanResult | ⭐ 完整规划结果：行程/预算/地图/天气 |

## API 文档

### REST API

| Method | Path | 说明 |
|--------|------|------|
| GET | `/api/conversations` | 会话列表 |
| POST | `/api/conversations` | 创建新会话 |
| DELETE | `/api/conversations/{id}` | 删除会话 |
| POST | `/api/chat/{conversation_id}` | **SSE 流式对话** (stream=true) |
| GET | `/api/conversations/{id}/messages` | 获取历史消息 |
| POST | `/api/trip/settings/{conversation_id}` | 保存旅行设置 |
| GET | `/api/trip/settings/{conversation_id}` | 获取旅行设置 |
| GET | `/api/trip/result/{plan_id}` | 获取单个规划结果 |
| GET | `/api/trip/results/{conversation_id}` | 获取会话所有规划结果 |
| PUT | `/api/trip/replan/{plan_id}` | 触发重新规划 |
| GET | `/api/map/poi` | POI 搜索 |
| GET | `/api/map/weather` | 天气查询 |

### SSE 事件类型

聊天接口 `/api/chat/{id}` 通过 Server-Sent Events 推送以下事件：

| type | 说明 | 触发时机 |
|------|------|---------|
| `user_saved` | 用户消息已保存 | 消息持久化后 |
| `token` | LLM 流式文本片段 | LLM 生成过程中持续推送 |
| `plan_ready` | 规划完成，含 `plan_id` | Planner 返回有效 JSON 后 |
| `done` | 对话完成，含 `message_id` | 对话正常结束 |
| `error` | 错误信息 | 任何异常 |

### A2A Agent Card 端点

```bash
curl http://localhost:8000/a2a/main/.well-known/agent-card.json       # 主 Agent
curl http://localhost:8000/a2a/weather/.well-known/agent-card.json    # 天气专家
curl http://localhost:8000/a2a/attraction/.well-known/agent-card.json # 景点专家
curl http://localhost:8000/a2a/hotel/.well-known/agent-card.json      # 酒店专家
curl http://localhost:8000/a2a/planner/.well-known/agent-card.json    # 规划专家
```

## 数据库设计

```
┌─────────────────────────────────────────────────────┐
│                   PostgreSQL 16                      │
│                                                      │
│  ┌──────────────┐     ┌──────────────────┐          │
│  │ conversations│────<│ messages          │          │
│  │              │     │  (1:N)            │          │
│  │ id (PK)      │     │  id (PK)          │          │
│  │ title        │     │  conversation_id  │          │
│  │ status       │     │  role             │          │
│  │ created_at   │     │  content          │          │
│  │ updated_at   │     │  metadata (JSONB) │          │
│  └──────┬───────┘     │  created_at       │          │
│         │             └──────────────────┘          │
│         │  (1:1)      ┌──────────────────┐          │
│         ├────────────<│ trip_settings    │          │
│         │             │  destination      │          │
│         │             │  start/end_date   │          │
│         │ (1:N)       │  transportation   │          │
│         │             │  accommodation    │          │
│         │             │  preferences(JSONB)│         │
│         │             └──────────────────┘          │
│         │ (1:N)       ┌──────────────────┐          │
│         └────────────<│ trip_plans       │          │
│                       │  plan_json (JSONB)│         │
│                       │  status           │          │
│                       │  version          │          │
│                       └──────────────────┘          │
│                                                      │
│  ┌──────────────────────────────────────────────┐   │
│  │  pgvector 扩展: 向量存储（用于知识库检索）      │   │
│  └──────────────────────────────────────────────┘   │
│                                                      │
│  ┌──────────────────────────────────────────────┐   │
│  │  Chroma: 知识库向量索引（DashScope embedding）  │   │
│  └──────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────┘
```

## 环境变量

```bash
# ── 必需 ──
LLM_API_KEY=sk-xxxxx          # DeepSeek API Key
AMAP_API_KEY=xxxxx            # 高德地图 Web API Key

# ── 可选 ──
LLM_MODEL_ID=deepseek-v4-pro  # 模型名称
LLM_BASE_URL=https://api.deepseek.com
LLM_TEMPERATURE=0.0
LLM_TIMEOUT=60

DB_HOST=localhost
DB_PORT=5432
DB_NAME=travel_assistant
DB_USER=postgres
DB_PASSWORD=postgres

TAVILY_API_KEY=               # 知识库搜索（可选）
DASHSCOPE_API_KEY=            # Embedding（可选）
UNSPLASH_ACCESS_KEY=          # 景点图片（可选）
UNSPLASH_SECRET_KEY=

# ── 前端 ──
VITE_API_BASE_URL=            # 前端 API 基础 URL
VITE_AMAP_WEB_JS_KEY=         # 高德 JS API Key
```

## 框架图（学习指南）

### 第一层：请求入口 → 路由分发

```
浏览器 (localhost:5173)
   │
   ├── 普通对话 ──→ POST /api/chat/{id} (SSE) ──→ chat.py:_stream_chat_response()
   │                                                    │
   │                                              _detect_intent()
   │                                              ├─ normal_chat
   │                                              ├─ start_planning → _handle_planning()
   │                                              └─ replan → _handle_planning()
   │
   ├── 旅行设置 ──→ POST /api/trip/settings/{id} ──→ trip.py
   │
   ├── 规划结果 ──→ GET /api/trip/result/{plan_id} ──→ trip.py
   │
   └── 会话管理 ──→ /api/conversations ──→ conversations.py
```

### 第二层：A2A 多智能体通信

```
MainAgentExecutor (编排者)
   │
   │  intent = "start_planning"
   │
   ├─ _handle_planning()
   │
   │   ┌──────────────────────────────────────────────┐
   │   │  asyncio.gather() 并行调用                     │
   │   │                                               │
   │   │  InternalA2AClient.call_agent("weather", q)   │
   │   │     │                                         │
   │   │     │  create_client(url)                     │
   │   │     │     → GET /a2a/weather/.well-known/     │
   │   │     │       agent-card.json                   │
   │   │     │     → BaseClient (JSON-RPC transport)   │
   │   │     │                                         │
   │   │     │  client.send_message(request)           │
   │   │     │     → POST /a2a/weather/ (JSON-RPC)     │
   │   │     │     → DefaultRequestHandler              │
   │   │     │       .on_message_send()                │
   │   │     │         → WeatherAgentExecutor          │
   │   │     │           .execute()                     │
   │   │     │             → ReAct 循环                 │
   │   │     │             → maps_weather MCP 工具     │
   │   │     │             → TaskArtifactUpdateEvent   │
   │   │     │         → SendMessageResponse(task=...)  │
   │   │     │     ← 响应流                             │
   │   │     │                                         │
   │   │     └─ 同样流程调用 attraction, hotel          │
   │   └──────────────────────────────────────────────┘
   │
   │   汇总天气+景点+酒店 → 构建 planner query
   │
   │   InternalA2AClient.call_agent("planner", query)
   │     → PlannerAgentExecutor.execute()
   │       → LLM.ainvoke() → 生成完整 JSON 旅行计划
   │
   └── TripPlan 验证 → 存 DB → plan_ready 事件 → 前端跳转
```

### 第三层：子 Agent 的 ReAct 循环 & MCP 工具

```
BaseSubAgentExecutor.execute()
   │
   │  ┌── Task(SUBMITTED)           A2A 协议：先注册任务
   │  ├── TaskStatusUpdateEvent(WORKING)
   │  │
   │  ├── ReAct 循环 (max 10 轮)
   │  │   │
   │  │   ├─ llm_with_tools.ainvoke(messages)
   │  │   │   LLM 返回: content 或 tool_calls
   │  │   │
   │  │   ├─ 无 tool_calls → break (收集完成)
   │  │   │
   │  │   └─ 有 tool_calls → 执行工具
   │  │       └─ tool.ainvoke(args)
   │  │           │
   │  │           │  maps_text_search    → 高德 POI 搜索
   │  │           │  maps_search_detail  → POI 详细信息
   │  │           │  maps_around_search  → 周边搜索
   │  │           │  maps_weather        → 天气预报
   │  │           │  ...
   │  │           │
   │  │           └─ ToolMessage → 追加到对话 → 下一轮
   │  │
   │  ├── TaskArtifactUpdateEvent     发送结果
   │  └── TaskStatusUpdateEvent(COMPLETED)
   │
   └── MCP 架构:
        langchain-mcp-adapters
          → MultiServerMCPClient (stdio)
            → uvx amap-mcp-server
              → 高德地图 API
                暴露 16 个 LangChain Tool
```

### 第四层：前端事件流

```
ChatMain.vue 发送消息 "开始规划"
   │
   │  createChatStream(conversationId, message, callbacks)
   │
   ├─ fetch POST /api/chat/{id} (SSE)
   │    │
   │    ├─ type: user_saved  → 确认消息已保存
   │    ├─ type: token       → 流式更新气泡文本
   │    ├─ type: plan_ready  → emit('planReady', planId)
   │    ├─ type: done        → 对话结束
   │    └─ type: error       → 显示错误
   │
   └─ ChatLayout.handlePlanReady(planId)
        router.push('/plan-result/' + planId)
          │
          ▼
        PlanResult.vue
          ├─ GET /api/trip/result/{planId}
          ├─ 行程概览卡片
          ├─ 预算明细（环形图）
          ├─ 高德地图标记（AMapLoader）
          ├─ 每日行程折叠面板
          └─ 天气预报列表
```

### 完整数据流——从用户填表到看到结果

```
1. 用户
   └→ PlanSetup.vue → 填写: 目的地/日期/交通/住宿/偏好
       └→ POST /api/trip/settings → 存入 trip_settings 表
       └→ router.push('/') 回到聊天

2. 用户
   └→ ChatMain.vue → 输入 "开始规划" → 发送 SSE 请求
       └→ _stream_chat_response()
           ├─ 查询 DB: trip_setting_row✅
           ├─ _detect_intent() → "start_planning"
           └─ _handle_planning(conversation_id, trip_setting_row, db)
               │
               ├── 构建 A2A Message
               │   metadata: chat_history + trip_setting + force_planning
               │
               ├── await builder.build() → RequestContext
               │
               ├── EventConsumer(event_queue)
               │   executor.execute(ctx, event_queue) ─┐
               │                                        │ (后台)
               │   MainAgentExecutor:                   │
               │   ├── _extract_metadata → trip_setting │
               │   ├── _detect_intent → start_planning  │
               │   └── _handle_planning:                │
               │       ├── asyncio.gather(              │
               │       │     weather(city, dates),      │
               │       │     attraction(city, prefs),   │
               │       │     hotel(city, accommodation) │
               │       │   )                             │
               │       │   → 每个都走 A2A HTTP 调用     │
               │       │   → LLM + MCP 工具实际查询     │
               │       │                                │
               │       └── planner(汇总结果)             │
               │           → LLM 生成完整 JSON          │
               │           → TripPlan 验证通过          │
               │           → Artifact: plan_ready      │
               │                                        │
               └── consumer.consume_all() ← 消费事件流   │
                   ├── 收到 token → SSE yield ─────────┘
                   ├── 收到 plan_ready → plan_json_str
                   └── 循环结束 → 存 TripPlan → 发 plan_ready 事件

3. 前端
   └→ SSE: type=plan_ready, plan_id=xxx
       └→ router.push('/plan-result/xxx')
           └→ PlanResult.vue 加载完整结果
               ├── 行程概览
               ├── 高德地图 + 景点标记
               ├── 每日行程详情
               └── 预算 & 天气
```

---

## 项目特点总结

| 维度 | 说明 |
|------|------|
| **协议标准** | 基于 Google A2A 1.0 协议，Agent 间松耦合，可独立替换 |
| **真实工具** | MCP 协议接入 16 个高德地图工具，LLM 自主决策工具调用 |
| **并行编排** | 主 Agent 并行调度 3 个子 Agent，asyncio.gather 非阻塞 |
| **流式体验** | SSE 全链路流式推送，从 LLM token → 编排进度 → 最终结果 |
| **类型安全** | 前后端全部强类型（Python Pydantic + TypeScript） |
| **生产就绪** | Docker Compose 一键部署，PostgreSQL 持久化，健康检查 |
| **新手友好** | 清晰的模块分层、单一职责 Agent、详尽的注释和文档 |
