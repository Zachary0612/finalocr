"""
AI 助手 API — 对话、总结、检索

路由前缀由 routes.py 统一注册，此处仅定义子路由。
"""

import logging
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from sqlalchemy import select, desc, delete as sa_delete

from app.api.deps import get_db, require_auth
from app.db.models import AiConversation
from app.services.ai_assistant_service import (
    ai_classify_documents,
    ai_search,
    apply_ocr_correction,
    chat,
    correct_page_ocr,
    summarize_batches,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/ai", tags=["AI Assistant"])


# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------

class ChatRequest(BaseModel):
    batch_ids: list[str] = Field(default_factory=list, description="选定的批次 ID 列表")
    message: str = Field(..., min_length=1, description="用户消息")
    history: list[dict[str, str]] = Field(default_factory=list, description="对话历史")


class ChatResponse(BaseModel):
    role: str = "assistant"
    content: str
    model: str | None = None
    usage: dict[str, Any] = Field(default_factory=dict)


class SummarizeRequest(BaseModel):
    batch_ids: list[str] = Field(..., min_length=1, description="要总结的批次 ID 列表")


class SummarizeResponse(BaseModel):
    summary: str
    batch_count: int
    model: str | None = None
    usage: dict[str, Any] = Field(default_factory=dict)


class SearchResponse(BaseModel):
    items: list[dict[str, Any]]
    total: int
    page: int
    page_size: int
    query: str


class ClassifyRequest(BaseModel):
    batch_id: str = Field(..., description="批次 ID")


class ClassifyResponse(BaseModel):
    batch_id: str
    classifications: list[dict[str, Any]] = Field(default_factory=list)
    total: int = 0
    model: str | None = None
    error: str | None = None


class CorrectOcrRequest(BaseModel):
    page_id: str = Field(..., description="页面 ID")


class CorrectOcrResponse(BaseModel):
    page_id: str
    batch_id: str | None = None
    page_index: int | None = None
    original: str = ""
    corrected: str = ""
    changes: list[dict[str, str]] = Field(default_factory=list)
    has_changes: bool = False
    model: str | None = None
    error: str | None = None


class ApplyOcrCorrectionRequest(BaseModel):
    page_id: str = Field(..., description="页面 ID")
    corrected_text: str = Field(..., description="纠错后文本")


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/chat", response_model=ChatResponse)
async def ai_chat(
    req: ChatRequest,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    """AI 对话 — 基于选定批次的智能问答。"""
    tenant_id = current.get("tenant_id", "default")
    result = await chat(
        db,
        batch_ids=req.batch_ids,
        tenant_id=tenant_id,
        message=req.message,
        history=req.history,
    )
    return ChatResponse(**result)


@router.post("/summarize", response_model=SummarizeResponse)
async def ai_summarize(
    req: SummarizeRequest,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    """AI 总结 — 对选定批次生成内容摘要。"""
    tenant_id = current.get("tenant_id", "default")
    result = await summarize_batches(
        db,
        batch_ids=req.batch_ids,
        tenant_id=tenant_id,
    )
    return SummarizeResponse(**result)


@router.get("/search", response_model=SearchResponse)
async def ai_content_search(
    q: str = Query(..., min_length=1, description="搜索关键词"),
    batch_ids: str | None = Query(None, description="逗号分隔的批次 ID，不传则全局搜索"),
    rerank: bool = Query(False, description="是否启用 LLM 语义重排序"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    """AI 内容检索 — 在文档 OCR 文本和归档记录中搜索，可选 LLM 重排序。"""
    tenant_id = current.get("tenant_id", "default")
    bid_list = [b.strip() for b in batch_ids.split(",") if b.strip()] if batch_ids else None
    result = await ai_search(
        db,
        query=q,
        batch_ids=bid_list,
        tenant_id=tenant_id,
        page=page,
        page_size=page_size,
        rerank=rerank,
    )
    return SearchResponse(**result)


@router.post("/classify", response_model=ClassifyResponse)
async def ai_classify(
    req: ClassifyRequest,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    """AI 文档分类 — 自动建议文种、主题和存放路径。"""
    tenant_id = current.get("tenant_id", "default")
    result = await ai_classify_documents(
        db, batch_id=req.batch_id, tenant_id=tenant_id,
    )
    return ClassifyResponse(**result)


@router.post("/correct-ocr", response_model=CorrectOcrResponse)
async def ai_correct_ocr(
    req: CorrectOcrRequest,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    """AI OCR 纠错 — 修正识别错误。"""
    result = await correct_page_ocr(db, page_id=req.page_id)
    return CorrectOcrResponse(**result)


@router.post("/apply-ocr-correction")
async def ai_apply_ocr_correction(
    req: ApplyOcrCorrectionRequest,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    """应用 OCR 纠错结果。"""
    result = await apply_ocr_correction(
        db, page_id=req.page_id, corrected_text=req.corrected_text,
    )
    return result


# ---------------------------------------------------------------------------
# Conversation persistence (per-user)
# ---------------------------------------------------------------------------

_MAX_CONVERSATIONS_PER_USER = 50


class SaveConversationRequest(BaseModel):
    conversation_id: str = Field(..., min_length=1)
    title: str = Field(default="新对话", max_length=200)
    messages: list[dict[str, Any]] = Field(default_factory=list)


@router.get("/conversations")
async def list_conversations(
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """获取当前用户的所有对话（仅元数据，不含 messages）。"""
    user_id = current.get("user_id")
    rows = (await db.execute(
        select(AiConversation)
        .where(AiConversation.user_id == user_id)
        .order_by(desc(AiConversation.updated_at))
        .limit(_MAX_CONVERSATIONS_PER_USER)
    )).scalars().all()
    return {
        "items": [
            {
                "id": r.conversation_id,
                "title": r.title,
                "updatedAt": r.updated_at.isoformat() if r.updated_at else None,
                "messageCount": len(r.messages_json or []),
            }
            for r in rows
        ]
    }


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: str,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """获取单个对话完整内容（含 messages）。"""
    user_id = current.get("user_id")
    row = (await db.execute(
        select(AiConversation).where(
            AiConversation.conversation_id == conversation_id,
            AiConversation.user_id == user_id,
        ).limit(1)
    )).scalar_one_or_none()
    if not row:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {
        "id": row.conversation_id,
        "title": row.title,
        "messages": row.messages_json or [],
        "updatedAt": row.updated_at.isoformat() if row.updated_at else None,
    }


@router.put("/conversations")
async def save_conversation(
    req: SaveConversationRequest,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """创建或更新对话（upsert）。"""
    user_id = current.get("user_id")
    row = (await db.execute(
        select(AiConversation).where(
            AiConversation.conversation_id == req.conversation_id,
            AiConversation.user_id == user_id,
        ).limit(1)
    )).scalar_one_or_none()

    if row:
        row.title = req.title
        row.messages_json = req.messages
    else:
        row = AiConversation(
            conversation_id=req.conversation_id,
            user_id=user_id,
            title=req.title,
            messages_json=req.messages,
        )
        db.add(row)

    await db.commit()
    await db.refresh(row)
    return {"id": row.conversation_id, "saved": True}


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """删除对话（仅限当前用户自己的）。"""
    user_id = current.get("user_id")
    result = await db.execute(
        sa_delete(AiConversation).where(
            AiConversation.conversation_id == conversation_id,
            AiConversation.user_id == user_id,
        )
    )
    await db.commit()
    return {"deleted": result.rowcount > 0}
