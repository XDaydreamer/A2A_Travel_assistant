"""旅行规划 API 路由"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from datetime import datetime

from ...db.engine import get_session
from ...db.models import Conversation, TripSetting, TripPlan, Message
from ...models.schemas import (
    TripSettingData, TripSettingResponse,
    TripPlanData, TripPlanListResponse,
    TripRequest, TripPlanResponse,
    RePlanRequest, ApiResponse,
)
from ...a2a.a2a_client import InternalA2AClient
from ...services.knowledge_service import ensure_city_knowledge

router = APIRouter(prefix="/trip", tags=["旅行规划"])


# ── 旅行设置 ──

@router.post("/settings/{conversation_id}", response_model=ApiResponse)
async def save_trip_settings(
    conversation_id: str,
    settings_data: TripSettingData,
    db: AsyncSession = Depends(get_session),
):
    """保存旅行设置（创建或更新）"""
    # 验证会话存在
    conv_result = await db.execute(
        select(Conversation).where(Conversation.id == conversation_id)
    )
    if not conv_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="会话不存在")

    # 查找现有设置
    result = await db.execute(
        select(TripSetting).where(TripSetting.conversation_id == conversation_id)
    )
    existing = result.scalar_one_or_none()

    if existing:
        # 更新
        existing.destination = settings_data.destination
        existing.start_date = datetime.strptime(settings_data.start_date, "%Y-%m-%d").date()
        existing.end_date = datetime.strptime(settings_data.end_date, "%Y-%m-%d").date()
        existing.transportation = settings_data.transportation
        existing.accommodation = settings_data.accommodation
        existing.preferences = settings_data.preferences
        existing.extra_notes = settings_data.extra_notes
        await db.commit()
        await db.refresh(existing)
        return ApiResponse(
            success=True,
            message="旅行设置已更新",
            data=existing.to_dict(),
        )
    else:
        # 创建
        trip_setting = TripSetting(
            conversation_id=conversation_id,
            destination=settings_data.destination,
            start_date=datetime.strptime(settings_data.start_date, "%Y-%m-%d").date(),
            end_date=datetime.strptime(settings_data.end_date, "%Y-%m-%d").date(),
            transportation=settings_data.transportation,
            accommodation=settings_data.accommodation,
            preferences=settings_data.preferences,
            extra_notes=settings_data.extra_notes or "",
        )
        db.add(trip_setting)

        # 同时添加一条系统消息到对话中
        sys_msg = Message(
            conversation_id=conversation_id,
            role="system",
            content=f"用户设置了旅行偏好：目的地={settings_data.destination}，"
                    f"日期={settings_data.start_date}至{settings_data.end_date}，"
                    f"交通={settings_data.transportation}，住宿={settings_data.accommodation}，"
                    f"偏好={settings_data.preferences}",
        )
        db.add(sys_msg)

        await db.commit()
        await db.refresh(trip_setting)

        return ApiResponse(
            success=True,
            message="旅行设置已保存",
            data=trip_setting.to_dict(),
        )


@router.get("/settings/{conversation_id}", response_model=TripSettingResponse)
async def get_trip_settings(
    conversation_id: str,
    db: AsyncSession = Depends(get_session),
):
    """获取旅行设置"""
    result = await db.execute(
        select(TripSetting).where(TripSetting.conversation_id == conversation_id)
    )
    setting = result.scalar_one_or_none()

    if not setting:
        return TripSettingResponse(success=False, data=None)

    return TripSettingResponse(
        success=True,
        data=TripSettingData(**setting.to_dict()),
    )


# ── 旅行规划 ──

@router.post("/plan/{conversation_id}", response_model=TripPlanResponse)
async def trigger_planning(
    conversation_id: str,
    db: AsyncSession = Depends(get_session),
):
    """触发旅行规划（非流式，供 API 调用）"""
    # 获取旅行设置
    result = await db.execute(
        select(TripSetting).where(TripSetting.conversation_id == conversation_id)
    )
    setting = result.scalar_one_or_none()
    if not setting:
        raise HTTPException(status_code=400, detail="请先设置旅行偏好")

    # 确保知识库有数据
    prefs = setting.preferences if isinstance(setting.preferences, list) else []
    await ensure_city_knowledge(setting.destination, prefs)

    # 计算旅行天数
    start = datetime.strptime(str(setting.start_date), "%Y-%m-%d")
    end = datetime.strptime(str(setting.end_date), "%Y-%m-%d")
    travel_days = (end - start).days + 1

    request = TripRequest(
        city=setting.destination,
        start_date=str(setting.start_date),
        end_date=str(setting.end_date),
        travel_days=travel_days,
        transportation=setting.transportation,
        accommodation=setting.accommodation,
        preferences=prefs,
        free_text_input=setting.extra_notes or "",
    )

    # 通过 A2A 协议调用 Main Agent 进行规划
    a2a_client = InternalA2AClient()

    # 构建规划查询
    prefs_str = ", ".join(prefs) if prefs else ""
    plan_query = (
        f"请规划旅行: 目的地={setting.destination}, "
        f"日期={setting.start_date}至{setting.end_date}, "
        f"交通={setting.transportation}, 住宿={setting.accommodation}, "
        f"偏好={prefs_str}, 额外要求={setting.extra_notes or '无'}"
    )

    # 打包上下文到 metadata
    import json as json_mod
    context_data = json_mod.dumps({
        "trip_setting": {
            "destination": setting.destination,
            "start_date": str(setting.start_date),
            "end_date": str(setting.end_date),
            "transportation": setting.transportation,
            "accommodation": setting.accommodation,
            "preferences": prefs,
            "extra_notes": setting.extra_notes or "",
        },
        "chat_history": [],
        "conversation_id": conversation_id,
        "force_planning": True,  # 跳过意图检测, 直接规划
    }, ensure_ascii=False)

    # 调用 Main Agent (通过 A2A)
    import httpx
    import uuid
    rpc_payload = {
        "jsonrpc": "2.0",
        "method": "message/stream",
        "params": {
            "message": {
                "message_id": str(uuid.uuid4()),
                "role": "ROLE_USER",
                "parts": [{"text": plan_query}],
                "metadata": {"context": context_data},
            },
        },
        "id": str(uuid.uuid4()),
    }

    full_result = ""
    async with httpx.AsyncClient(timeout=httpx.Timeout(180.0)) as client:
        async with client.stream(
            "POST",
            "http://localhost:8000/a2a/main/",
            json=rpc_payload,
            headers={"Content-Type": "application/json"},
        ) as response:
            async for line in response.aiter_lines():
                if not line or not line.startswith("data:"):
                    continue
                data_str = line[len("data:"):].strip()
                if not data_str:
                    continue
                try:
                    event = json_mod.loads(data_str)
                    result_obj = event.get("result", {})
                    if isinstance(result_obj, dict):
                        artifact = result_obj.get("artifact", {})
                        if artifact:
                            for part in artifact.get("parts", []):
                                text = part.get("text", "")
                                if text:
                                    full_result += text
                except json_mod.JSONDecodeError:
                    continue

    # 从 A2A 结果中提取 JSON 并解析
    from ...models.schemas import TripPlan as TripPlanModel
    try:
        # 尝试从 full_result 中提取 JSON
        json_str = full_result
        if "```json" in full_result:
            start = full_result.find("```json") + 7
            end = full_result.find("```", start)
            json_str = full_result[start:end].strip()
        elif "```" in full_result:
            start = full_result.find("```") + 3
            end = full_result.find("```", start)
            json_str = full_result[start:end].strip()
        elif "{" in full_result and "}" in full_result:
            start = full_result.find("{")
            end = full_result.rfind("}") + 1
            json_str = full_result[start:end]

        import json as json_mod2
        plan_data = json_mod2.loads(json_str)
        trip_plan = TripPlanModel(**plan_data)
    except Exception as parse_err:
        raise HTTPException(
            status_code=500,
            detail=f"规划结果解析失败: {parse_err}"
        )

    # 确定版本号
    version_result = await db.execute(
        select(TripPlan)
        .where(TripPlan.conversation_id == conversation_id)
        .order_by(desc(TripPlan.version))
        .limit(1)
    )
    latest = version_result.scalar_one_or_none()
    new_version = (latest.version + 1) if latest else 1

    # 保存规划结果
    plan_record = TripPlan(
        conversation_id=conversation_id,
        plan_json=plan_data,
        status="final",
        version=new_version,
    )
    db.add(plan_record)
    await db.commit()
    await db.refresh(plan_record)

    return TripPlanResponse(
        success=True,
        message="旅行规划完成",
        data=trip_plan,
    )


@router.get("/result/{plan_id}", response_model=ApiResponse)
async def get_plan_result(
    plan_id: str,
    db: AsyncSession = Depends(get_session),
):
    """获取规划结果"""
    result = await db.execute(
        select(TripPlan).where(TripPlan.id == plan_id)
    )
    plan = result.scalar_one_or_none()

    if not plan:
        raise HTTPException(status_code=404, detail="规划结果不存在")

    return ApiResponse(
        success=True,
        data=plan.to_dict(),
    )


@router.get("/results/{conversation_id}", response_model=TripPlanListResponse)
async def list_plan_results(
    conversation_id: str,
    db: AsyncSession = Depends(get_session),
):
    """获取会话的所有规划结果"""
    result = await db.execute(
        select(TripPlan)
        .where(TripPlan.conversation_id == conversation_id)
        .order_by(desc(TripPlan.version))
    )
    plans = result.scalars().all()

    return TripPlanListResponse(
        success=True,
        data=[
            TripPlanData(
                id=str(p.id),
                conversation_id=str(p.conversation_id),
                plan_json=p.plan_json,
                status=p.status,
                version=p.version,
                created_at=p.created_at.isoformat() if p.created_at else None,
                updated_at=p.updated_at.isoformat() if p.updated_at else None,
            )
            for p in plans
        ],
    )


@router.put("/replan/{plan_id}", response_model=TripPlanResponse)
async def replan(
    plan_id: str,
    req: RePlanRequest,
    db: AsyncSession = Depends(get_session),
):
    """重新规划（带用户反馈）"""
    result = await db.execute(
        select(TripPlan).where(TripPlan.id == plan_id)
    )
    plan = result.scalar_one_or_none()
    if not plan:
        raise HTTPException(status_code=404, detail="规划结果不存在")

    setting_result = await db.execute(
        select(TripSetting).where(TripSetting.conversation_id == req.conversation_id)
    )
    setting = setting_result.scalar_one_or_none()
    if not setting:
        raise HTTPException(status_code=400, detail="旅行设置不存在")

    setting.extra_notes = (setting.extra_notes or "") + f"\n[用户反馈 v{plan.version + 1}]: {req.feedback}"

    return await trigger_planning(req.conversation_id, db)


# ── 健康检查（兼容旧接口）──

@router.get("/health")
async def trip_health():
    """旅行规划服务健康检查"""
    from ...services.amap_service import get_amap_tools
    tools = get_amap_tools()
    return {
        "status": "healthy",
        "service": "trip-planner",
        "amap_tools": len(tools),
    }


# ── 兼容旧 API：POST /api/trip/plan ──

@router.post("/plan", response_model=TripPlanResponse)
async def plan_trip_legacy(request: TripRequest):
    """生成旅行计划（旧版兼容，不依赖数据库）

    通过 A2A 协议调用 Main Agent 进行规划。
    """
    try:
        prefs_str = ", ".join(request.preferences) if request.preferences else ""
        plan_query = (
            f"请规划旅行: 目的地={request.city}, "
            f"日期={request.start_date}至{request.end_date}, "
            f"交通={request.transportation}, 住宿={request.accommodation}, "
            f"偏好={prefs_str}, 额外要求={request.free_text_input or '无'}"
        )

        import json as json_mod
        context_data = json_mod.dumps({
            "trip_setting": {
                "destination": request.city,
                "start_date": request.start_date,
                "end_date": request.end_date,
                "transportation": request.transportation,
                "accommodation": request.accommodation,
                "preferences": request.preferences,
                "extra_notes": request.free_text_input or "",
            },
            "chat_history": [],
            "force_planning": True,
        }, ensure_ascii=False)

        import httpx, uuid
        rpc_payload = {
            "jsonrpc": "2.0",
            "method": "message/stream",
            "params": {
                "message": {
                    "message_id": str(uuid.uuid4()),
                    "role": "ROLE_USER",
                    "parts": [{"text": plan_query}],
                    "metadata": {"context": context_data},
                },
            },
            "id": str(uuid.uuid4()),
        }

        full_result = ""
        async with httpx.AsyncClient(timeout=httpx.Timeout(180.0)) as client:
            async with client.stream(
                "POST",
                "http://localhost:8000/a2a/main/",
                json=rpc_payload,
                headers={"Content-Type": "application/json"},
            ) as response:
                async for line in response.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    data_str = line[len("data:"):].strip()
                    if not data_str:
                        continue
                    try:
                        event = json_mod.loads(data_str)
                        result_obj = event.get("result", {})
                        if isinstance(result_obj, dict):
                            artifact = result_obj.get("artifact", {})
                            if artifact:
                                for part in artifact.get("parts", []):
                                    text = part.get("text", "")
                                    if text:
                                        full_result += text
                    except json_mod.JSONDecodeError:
                        continue

        # 提取 JSON
        json_str = full_result
        if "```json" in full_result:
            start = full_result.find("```json") + 7
            end = full_result.find("```", start)
            json_str = full_result[start:end].strip()
        elif "```" in full_result:
            start = full_result.find("```") + 3
            end = full_result.find("```", start)
            json_str = full_result[start:end].strip()
        elif "{" in full_result and "}" in full_result:
            start = full_result.find("{")
            end = full_result.rfind("}") + 1
            json_str = full_result[start:end]

        plan_data = json_mod.loads(json_str)
        from ...models.schemas import TripPlan as TripPlanModel
        trip_plan = TripPlanModel(**plan_data)

        return TripPlanResponse(
            success=True,
            message="旅行计划生成成功",
            data=trip_plan,
        )
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"生成旅行计划失败: {str(e)}"
        )
