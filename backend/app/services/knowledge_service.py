"""知识库服务：Tavily 搜索 + DashScope Embedding + Chroma 向量存储与检索"""

import json
import os
import math
from typing import List, Optional, Dict, Any
from openai import OpenAI
import chromadb
from chromadb.config import Settings as ChromaSettings
from ..config import get_settings


# ── Chroma 客户端（单例）──

_chroma_client: Optional[chromadb.PersistentClient] = None


def _get_chroma_client() -> chromadb.PersistentClient:
    """获取 Chroma 持久化客户端"""
    global _chroma_client
    if _chroma_client is None:
        settings = get_settings()
        persist_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            settings.chroma_persist_dir,
        )
        os.makedirs(persist_dir, exist_ok=True)
        _chroma_client = chromadb.PersistentClient(
            path=persist_dir,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
    return _chroma_client


def _get_knowledge_collection() -> Any:
    """获取知识库 Collection（不存在则创建）"""
    client = _get_chroma_client()
    return client.get_or_create_collection(
        name="travel_knowledge",
        metadata={"hnsw:space": "cosine"},
    )


# ── Tavily 搜索 ──

async def search_city_attractions(city: str, preferences: List[str] = None) -> List[Dict[str, Any]]:
    """使用 Tavily 搜索城市景点信息"""
    settings = get_settings()
    if not settings.tavily_api_key or settings.tavily_api_key.startswith("YOUR_"):
        print("[Knowledge] Tavily API Key 未配置，跳过搜索")
        return []

    try:
        from tavily import TavilyClient
        client = TavilyClient(api_key=settings.tavily_api_key)

        prefs_str = " ".join(preferences) if preferences else ""
        query = f"{city} 旅游攻略 必去景点 {prefs_str} 推荐"
        query = query.strip()

        response = client.search(
            query=query,
            search_depth="advanced",
            max_results=10,
            include_answer=True,
        )

        results = []
        if response.get("answer"):
            results.append({
                "title": f"{city}旅游概览",
                "content": response["answer"],
                "url": "",
                "score": 1.0,
            })

        for r in response.get("results", []):
            results.append({
                "title": r.get("title", ""),
                "content": r.get("content", ""),
                "url": r.get("url", ""),
                "score": r.get("score", 0.0),
            })

        return results
    except ImportError:
        print("[Knowledge] tavily-python 未安装")
        return []
    except Exception as e:
        print(f"[Knowledge] Tavily 搜索失败: {e}")
        return []


# ── Embedding 生成 ──

def _get_embedding_client() -> Optional[OpenAI]:
    """获取 Embedding 客户端"""
    settings = get_settings()
    if not settings.dashscope_api_key or settings.dashscope_api_key.startswith("YOUR_"):
        print("[Knowledge] DashScope API Key 未配置")
        return None
    return OpenAI(
        api_key=settings.dashscope_api_key,
        base_url=settings.embedding_base_url,
    )


async def generate_embeddings(texts: List[str]) -> List[List[float]]:
    """调用 DashScope text-embedding-v3 生成向量"""
    client = _get_embedding_client()
    if not client:
        return [[] for _ in texts]

    settings = get_settings()
    try:
        response = client.embeddings.create(
            model=settings.embedding_model,
            input=texts,
            dimensions=settings.embedding_dim,
        )
        return [d.embedding for d in response.data]
    except Exception as e:
        print(f"[Knowledge] Embedding 生成失败: {e}")
        return [[] for _ in texts]


async def generate_single_embedding(text: str) -> List[float]:
    """生成单个文本的向量"""
    results = await generate_embeddings([text])
    return results[0] if results else []


# ── LLM 提取结构化知识 ──

async def extract_knowledge_from_search(
    search_results: List[Dict[str, Any]],
    city: str,
) -> List[Dict[str, Any]]:
    """使用 LLM 从搜索结果中提取结构化景点/攻略信息"""
    if not search_results:
        return []

    from .llm_service import get_llm

    llm = get_llm()
    search_text = "\n\n---\n\n".join([
        f"标题: {r['title']}\n内容: {r['content']}\n来源: {r['url']}"
        for r in search_results[:8]
    ])

    prompt = f"""请从以下关于{city}的搜索结果中提取结构化的旅行知识。

对每个景点/建议，提取：
- name: 景点/地点名称
- category: 类别（attraction/tip/restaurant/hotel/transport）
- description: 详细描述（100-300字）
- highlights: 亮点关键词（数组）
- suitable_for: 适合人群（如"家庭""情侣""独自旅行"等）

返回纯 JSON 数组格式，不要有其他内容：
[
  {{
    "name": "...",
    "category": "attraction",
    "description": "...",
    "highlights": ["...", "..."],
    "suitable_for": ["..."]
  }}
]

搜索结果：
{search_text[:6000]}"""

    try:
        response = await llm.ainvoke(prompt)
        content = response.content if hasattr(response, 'content') else str(response)

        # 提取 JSON
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0]
        elif "```" in content:
            content = content.split("```")[1].split("```")[0]
        elif "[" in content:
            content = content[content.find("["):content.rfind("]")+1]

        items = json.loads(content)
        return items
    except Exception as e:
        print(f"[Knowledge] LLM 提取失败: {e}")
        return []


# ── Chroma 存储与检索 ──

async def store_knowledge(
    city: str,
    items: List[Dict[str, Any]],
    source_urls: List[str] = None,
) -> int:
    """将知识条目存入 Chroma，返回存入数量"""
    if not items:
        return 0

    collection = _get_knowledge_collection()

    # 准备数据
    ids = []
    documents = []
    metadatas = []
    texts_for_embedding = []

    for i, item in enumerate(items):
        item_id = f"{city}_{item.get('name', '')}_{i}"
        item_id = item_id.replace(" ", "_").replace("/", "_")[:512]

        ids.append(item_id)
        documents.append(item.get("description", ""))
        metadatas.append({
            "city": city,
            "name": item.get("name", ""),
            "category": item.get("category", "attraction"),
            "source_url": source_urls[i] if source_urls and i < len(source_urls) else "",
            "highlights": json.dumps(item.get("highlights", []), ensure_ascii=False),
            "suitable_for": json.dumps(item.get("suitable_for", []), ensure_ascii=False),
            "content": json.dumps(item, ensure_ascii=False),
        })
        texts_for_embedding.append(
            f"{item.get('name', '')}: {item.get('description', '')}"
        )

    # 批量生成 embedding
    embeddings = await generate_embeddings(texts_for_embedding)

    # 存入 Chroma
    valid_items = []
    for i in range(len(ids)):
        if embeddings[i]:
            valid_items.append(i)

    if valid_items:
        collection.add(
            ids=[ids[i] for i in valid_items],
            documents=[documents[i] for i in valid_items],
            metadatas=[metadatas[i] for i in valid_items],
            embeddings=[embeddings[i] for i in valid_items],
        )

    stored = len(valid_items)
    print(f"[Knowledge] 已存储 {stored} 条知识到 Chroma (城市: {city})")
    return stored


async def search_similar(
    query: str,
    city: Optional[str] = None,
    top_k: int = 10,
    content_type: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """语义检索知识库（通过 Chroma）"""
    query_embedding = await generate_single_embedding(query)
    if not query_embedding:
        return []

    collection = _get_knowledge_collection()

    # 构建过滤条件
    where_filter = None
    if city:
        where_filter = {"city": city}

    try:
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where_filter,
            include=["documents", "metadatas", "distances"],
        )
    except Exception as e:
        print(f"[Knowledge] Chroma 查询失败: {e}")
        return []

    scored = []
    if results.get("ids") and results["ids"][0]:
        for i in range(len(results["ids"][0])):
            metadata = results["metadatas"][0][i] or {}
            distance = results["distances"][0][i] if results.get("distances") else 0

            # 按 content_type 过滤（Chroma 目前 where 支持有限，这里做二次过滤）
            ct = metadata.get("category", "")
            if content_type and ct != content_type:
                continue

            # 将 cosine 距离转为相似度（Chroma 使用 HNSW cosine space）
            similarity = round(1.0 - distance, 4) if distance is not None else 0.0

            scored.append({
                "id": results["ids"][0][i],
                "city": metadata.get("city", ""),
                "content": metadata.get("content", ""),
                "content_type": ct,
                "source_url": metadata.get("source_url", ""),
                "metadata": metadata,
                "similarity": similarity,
            })

    # 重新按 content_type 过滤并限制 top_k
    scored.sort(key=lambda x: x["similarity"], reverse=True)
    return scored[:top_k]


async def get_city_knowledge_count(city: str) -> int:
    """检查某城市知识库条目数"""
    collection = _get_knowledge_collection()
    try:
        result = collection.get(where={"city": city})
        return len(result.get("ids", []))
    except Exception:
        return 0


async def ensure_city_knowledge(
    city: str,
    preferences: List[str] = None,
) -> bool:
    """确保某城市的知识库中有数据，无则自动采集"""
    count = await get_city_knowledge_count(city)
    if count > 0:
        print(f"[Knowledge] 城市 '{city}' 已有 {count} 条知识，跳过采集")
        return True

    print(f"[Knowledge] 城市 '{city}' 无数据，开始采集...")
    search_results = await search_city_attractions(city, preferences)

    if not search_results:
        print(f"[Knowledge] 城市 '{city}' 搜索无结果")
        return False

    items = await extract_knowledge_from_search(search_results, city)
    if items:
        await store_knowledge(city, items)
        return True

    return False
