"""
AI 助手服务 — 对话、总结、内容检索

提供面向用户的 AI 能力：
  - 批次内容总结（单批次/多批次）
  - 基于文档内容的智能问答（RAG）
  - AI 增强的内容检索
"""

import logging
import re
from typing import Any

from sqlalchemy import select, func as sa_func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    BatchRecord,
    DocVersion,
    PageRecord,
    ArchiveRecord,
)
from app.llm.base import LLMMessage
from app.llm.client import get_llm_client

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# 内部工具
# ---------------------------------------------------------------------------

_MAX_CONTEXT_CHARS = 60_000  # 送入 LLM 的最大文本长度
_THINK_RE = re.compile(r"<think>[\s\S]*?</think>\s*", re.IGNORECASE)


def _strip_think(text: str) -> str:
    """移除 MiniMax 等模型输出中的 <think>…</think> 推理痕迹。"""
    return _THINK_RE.sub("", text).strip() if text else text


async def _collect_batch_context(db: AsyncSession, batch_id: str, tenant_id: str) -> dict[str, Any]:
    """收集单个批次的上下文信息（文档列表 + OCR 文本摘要）。"""

    # 批次基本信息
    batch = (await db.execute(
        select(BatchRecord).where(BatchRecord.batch_id == batch_id).limit(1)
    )).scalar_one_or_none()
    if not batch:
        return {"batch_id": batch_id, "error": "batch_not_found"}

    # 文档单元
    doc_versions = (await db.execute(
        select(DocVersion).where(
            DocVersion.batch_id == batch_id,
            DocVersion.is_current.is_(True),
        ).order_by(DocVersion.sort_index)
    )).scalars().all()

    docs_info = []
    all_page_ids: list[str] = []
    for dv in doc_versions:
        page_ids = list(dv.page_ids_json or [])
        all_page_ids.extend(page_ids)
        meta = dict(dv.metadata_json or {})
        docs_info.append({
            "doc_id": dv.doc_id,
            "title": meta.get("title") or meta.get("archive_no") or dv.doc_id,
            "page_count": len(page_ids),
            "archive_no": meta.get("archive_no", ""),
            "responsible": meta.get("responsible", ""),
            "date": meta.get("date", ""),
        })

    # 归档记录
    archive_records = (await db.execute(
        select(ArchiveRecord).where(ArchiveRecord.batch_id == batch_id)
    )).scalars().all()

    archive_info = []
    for ar in archive_records:
        archive_info.append({
            "archive_no": ar.archive_no or "",
            "title": ar.title or "",
            "responsible": ar.responsible or "",
            "date": ar.date or "",
            "doc_no": ar.doc_no or "",
            "pages": ar.pages or "",
        })

    # OCR 文本（截取）
    ocr_texts: list[str] = []
    total_chars = 0
    if all_page_ids:
        pages = (await db.execute(
            select(PageRecord.page_id, PageRecord.page_index, PageRecord.ocr_text)
            .where(PageRecord.page_id.in_(all_page_ids))
            .order_by(PageRecord.page_index)
        )).all()
        for pid, pidx, text in pages:
            if not text:
                continue
            snippet = text[:2000]
            if total_chars + len(snippet) > _MAX_CONTEXT_CHARS:
                ocr_texts.append(f"[第{pidx+1}页] {text[:500]}...")
                break
            ocr_texts.append(f"[第{pidx+1}页] {snippet}")
            total_chars += len(snippet)

    return {
        "batch_id": batch_id,
        "status": batch.status,
        "final_status": batch.final_status,
        "doc_count": len(docs_info),
        "total_pages": sum(d["page_count"] for d in docs_info),
        "docs": docs_info,
        "archive_records": archive_info,
        "ocr_text_preview": "\n".join(ocr_texts),
    }


def _format_batch_context(ctx: dict[str, Any]) -> str:
    """将批次上下文格式化为 LLM 可读的文本。"""
    if ctx.get("error"):
        return f"[批次 {ctx['batch_id']}] 未找到"

    lines = [
        f"## 批次: {ctx['batch_id']}",
        f"状态: {ctx.get('status', '未知')} | 文档数: {ctx['doc_count']} | 总页数: {ctx['total_pages']}",
    ]

    if ctx.get("archive_records"):
        lines.append("\n### 归档记录:")
        for ar in ctx["archive_records"]:
            lines.append(f"- 档号: {ar['archive_no']}, 题名: {ar['title']}, 责任者: {ar['responsible']}, 日期: {ar['date']}")

    if ctx.get("docs"):
        lines.append("\n### 文档单元:")
        for d in ctx["docs"]:
            lines.append(f"- {d['title']} ({d['page_count']}页) 档号={d['archive_no']} 责任者={d['responsible']}")

    if ctx.get("ocr_text_preview"):
        lines.append("\n### OCR 文本内容:")
        lines.append(ctx["ocr_text_preview"])

    return "\n".join(lines)


async def _collect_all_batches_index(db: AsyncSession, tenant_id: str) -> str:
    """Lightweight index of ALL tenant batches (no OCR text) for global search queries."""
    batches = (await db.execute(
        select(BatchRecord)
        .where(BatchRecord.tenant_id == tenant_id)
        .order_by(BatchRecord.created_at.desc())
        .limit(200)
    )).scalars().all()
    if not batches:
        return "系统中暂无批次数据。"

    batch_ids = [b.batch_id for b in batches]

    # Collect doc titles and archive info per batch
    doc_versions = (await db.execute(
        select(DocVersion)
        .where(DocVersion.batch_id.in_(batch_ids), DocVersion.is_current.is_(True))
        .order_by(DocVersion.batch_id, DocVersion.sort_index)
    )).scalars().all()
    docs_by_batch: dict[str, list] = {}
    for dv in doc_versions:
        meta = dict(dv.metadata_json or {})
        docs_by_batch.setdefault(dv.batch_id, []).append(
            meta.get("title") or meta.get("archive_no") or dv.doc_id
        )

    archive_records = (await db.execute(
        select(ArchiveRecord)
        .where(ArchiveRecord.batch_id.in_(batch_ids))
    )).scalars().all()
    ar_by_batch: dict[str, list] = {}
    for ar in archive_records:
        ar_by_batch.setdefault(ar.batch_id, []).append(
            f"档号={ar.archive_no or ''} 题名={ar.title or ''} 责任者={ar.responsible or ''}"
        )

    # Also collect a snippet of OCR text per batch (first 500 chars from first page)
    page_snippets: dict[str, str] = {}
    all_page_ids_map: dict[str, list[str]] = {}
    for dv in doc_versions:
        pids = list(dv.page_ids_json or [])
        if pids and dv.batch_id not in all_page_ids_map:
            all_page_ids_map[dv.batch_id] = pids[:3]  # first 3 pages only

    flat_page_ids = [pid for pids in all_page_ids_map.values() for pid in pids]
    if flat_page_ids:
        pages = (await db.execute(
            select(PageRecord.batch_id, PageRecord.ocr_text)
            .where(PageRecord.page_id.in_(flat_page_ids[:600]))
        )).all()
        for bid, text in pages:
            if text and bid not in page_snippets:
                page_snippets[bid] = (text[:500]).replace("\n", " ")

    lines = [f"系统中共有 {len(batches)} 个批次：\n"]
    for b in batches:
        doc_titles = docs_by_batch.get(b.batch_id, [])
        ar_info = ar_by_batch.get(b.batch_id, [])
        snippet = page_snippets.get(b.batch_id, "")
        created = b.created_at.strftime("%Y-%m-%d %H:%M") if b.created_at else ""
        entry = f"- 批次: {b.batch_id} | 状态: {b.status} | 创建: {created} | 文档: {len(doc_titles)}个"
        if doc_titles:
            entry += f"\n  题名: {'; '.join(doc_titles[:5])}"
        if ar_info:
            entry += f"\n  归档: {'; '.join(ar_info[:3])}"
        if snippet:
            entry += f"\n  内容摘要: {snippet[:300]}"
        lines.append(entry)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 公开 API
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """你是一个专业的档案数字化 AI 助手。你可以帮助用户：
1. 总结批次内文档的内容和主题
2. 回答关于文档内容的问题
3. 在文档中搜索特定信息
4. 对比分析多个批次的文档

请基于提供的文档上下文信息回答问题。如果上下文中没有相关信息，请如实告知。
回答请使用中文，保持专业、简洁。"""


async def chat(
    db: AsyncSession,
    *,
    batch_ids: list[str],
    tenant_id: str,
    message: str,
    history: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """AI 对话 — 基于选定批次的 RAG 问答。"""
    llm = get_llm_client()
    if not llm.is_available():
        return {"role": "assistant", "content": "LLM 服务未配置，请检查 .env 中的 LLM_BASE_URL 和 LLM_MODEL 设置。", "usage": {}}

    # 收集批次上下文
    effective_ids = list(batch_ids[:10]) if batch_ids else []
    is_global = not effective_ids

    if is_global:
        # 全局模式：加载所有批次的轻量级索引（含题名、归档信息、内容摘要）
        context_block = await _collect_all_batches_index(db, tenant_id)
        scope_hint = "系统中所有批次的索引信息（全库问答模式）"
    else:
        contexts = []
        for bid in effective_ids:
            ctx = await _collect_batch_context(db, bid, tenant_id)
            contexts.append(_format_batch_context(ctx))
        if contexts:
            scope_hint = "用户选择的批次"
            context_block = "\n\n---\n\n".join(contexts)
        else:
            scope_hint = "（暂无批次数据）"
            context_block = "系统中暂无批次数据。"

    # 构建消息（MiniMax 等平台仅允许单条 system 消息，合并为一条）
    system_content = f"{SYSTEM_PROMPT}\n\n以下是{scope_hint}的文档信息：\n\n{context_block}"
    messages: list[LLMMessage] = [
        LLMMessage(role="system", content=system_content),
    ]

    # 历史消息
    for msg in (history or [])[-10:]:
        messages.append(LLMMessage(role=msg.get("role", "user"), content=msg.get("content", "")))

    messages.append(LLMMessage(role="user", content=message))

    try:
        resp = await llm.chat_completion(messages, temperature=0.3, timeout_seconds=120)
        return {
            "role": "assistant",
            "content": _strip_think(resp.content),
            "model": resp.model,
            "usage": resp.raw_usage,
        }
    except Exception as e:
        logger.exception("AI chat failed")
        return {"role": "assistant", "content": f"AI 服务调用失败: {e}", "usage": {}}


async def summarize_batches(
    db: AsyncSession,
    *,
    batch_ids: list[str],
    tenant_id: str,
) -> dict[str, Any]:
    """对选定批次生成 AI 总结。"""
    llm = get_llm_client()
    if not llm.is_available():
        return {"summary": "LLM 服务未配置。", "batch_count": len(batch_ids), "usage": {}}

    contexts = []
    for bid in batch_ids[:10]:
        ctx = await _collect_batch_context(db, bid, tenant_id)
        contexts.append(_format_batch_context(ctx))

    context_block = "\n\n---\n\n".join(contexts)

    prompt = f"""请对以下{len(batch_ids)}个批次的文档内容进行总结分析：

{context_block}

请从以下维度进行总结：
1. **整体概述**: 这些批次包含什么类型的文档
2. **关键信息**: 主要的发文单位、日期范围、重要题名
3. **统计信息**: 文档数量、页数等
4. **内容要点**: 文档的核心内容和主题

请用结构化的方式输出总结。"""

    messages = [
        LLMMessage(role="system", content="你是一个专业的档案管理 AI 助手，擅长对档案文档进行总结分析。"),
        LLMMessage(role="user", content=prompt),
    ]

    try:
        resp = await llm.chat_completion(messages, temperature=0.2, timeout_seconds=120)
        return {
            "summary": _strip_think(resp.content),
            "batch_count": len(batch_ids),
            "model": resp.model,
            "usage": resp.raw_usage,
        }
    except Exception as e:
        logger.exception("AI summarize failed")
        return {"summary": f"总结生成失败: {e}", "batch_count": len(batch_ids), "usage": {}}


async def ai_search(
    db: AsyncSession,
    *,
    query: str,
    batch_ids: list[str] | None = None,
    tenant_id: str,
    page: int = 1,
    page_size: int = 20,
    rerank: bool = False,
) -> dict[str, Any]:
    """AI 增强的内容检索 — 关键词 + 可选 LLM 重排序。"""
    from sqlalchemy import or_, desc

    keyword = f"%{query}%"
    is_scoped = bool(batch_ids)
    # Rerank 模式：第一页多取候选，后续页正常分页
    fetch_limit = page_size * 3 if (rerank and page == 1) else page_size

    # 在 PageRecord 中搜索 OCR 文本
    page_stmt = select(
        PageRecord.batch_id,
        PageRecord.page_id,
        PageRecord.page_index,
        PageRecord.ocr_text,
    ).where(PageRecord.ocr_text.ilike(keyword))

    if is_scoped:
        page_stmt = page_stmt.where(PageRecord.batch_id.in_(batch_ids))

    page_stmt = page_stmt.order_by(PageRecord.batch_id, PageRecord.page_index)
    page_stmt = page_stmt.limit(fetch_limit).offset((page - 1) * page_size)

    results = (await db.execute(page_stmt)).all()

    # 计算总数
    count_stmt = select(sa_func.count()).select_from(
        select(PageRecord.page_id).where(PageRecord.ocr_text.ilike(keyword))
    )
    if is_scoped:
        count_stmt = select(sa_func.count()).select_from(
            select(PageRecord.page_id).where(
                PageRecord.ocr_text.ilike(keyword),
                PageRecord.batch_id.in_(batch_ids),
            )
        )
    total = (await db.execute(count_stmt)).scalar() or 0

    # 在 ArchiveRecord 中搜索
    ar_stmt = select(ArchiveRecord).where(
        or_(
            ArchiveRecord.title.ilike(keyword),
            ArchiveRecord.archive_no.ilike(keyword),
            ArchiveRecord.doc_no.ilike(keyword),
            ArchiveRecord.responsible.ilike(keyword),
            ArchiveRecord.remarks.ilike(keyword),
        )
    )
    if is_scoped:
        ar_stmt = ar_stmt.where(ArchiveRecord.batch_id.in_(batch_ids))
    ar_stmt = ar_stmt.order_by(desc(ArchiveRecord.created_at)).limit(fetch_limit)
    archive_hits = (await db.execute(ar_stmt)).scalars().all()

    # 格式化结果
    items = []

    for bid, pid, pidx, ocr_text in results:
        # 截取匹配片段
        snippet = _cut_around(ocr_text or "", query, radius=120)
        items.append({
            "type": "page",
            "batch_id": bid,
            "page_id": pid,
            "page_index": pidx,
            "snippet": snippet,
        })

    for ar in archive_hits:
        items.append({
            "type": "archive",
            "batch_id": ar.batch_id,
            "archive_no": ar.archive_no,
            "title": ar.title,
            "responsible": ar.responsible,
            "date": ar.date,
        })

    # LLM 语义重排序（仅首页生效）
    if rerank and page == 1 and len(items) > 1:
        try:
            items = await _llm_rerank(query, items)
        except Exception:
            logger.warning("LLM rerank failed, keeping original order", exc_info=True)
        items = items[:page_size]

    return {
        "items": items,
        "total": total + len(archive_hits),
        "page": page,
        "page_size": page_size,
        "query": query,
    }


def _cut_around(text: str, keyword: str, radius: int = 120) -> str:
    """从文本中截取关键词周围的片段。"""
    if not text or not keyword:
        return text[:200] if text else ""
    lower_text = text.lower()
    lower_kw = keyword.lower()
    idx = lower_text.find(lower_kw)
    if idx < 0:
        return text[:200]
    start = max(0, idx - radius)
    end = min(len(text), idx + len(keyword) + radius)
    snippet = text[start:end]
    if start > 0:
        snippet = "..." + snippet
    if end < len(text):
        snippet = snippet + "..."
    return snippet


def _parse_llm_json_list(raw: str) -> list:
    """解析 LLM 返回的 JSON，兼容裸数组或包裹对象。"""
    import json as _json

    parsed = _json.loads(raw.strip())
    if isinstance(parsed, list):
        return parsed
    if isinstance(parsed, dict):
        for k in ("results", "rankings", "scores", "data",
                   "suggestions", "docs", "classifications", "items"):
            if isinstance(parsed.get(k), list):
                return parsed[k]
        return next((v for v in parsed.values() if isinstance(v, list)), [])
    return []


# ---------------------------------------------------------------------------
# Feature: 搜索 LLM 重排序
# ---------------------------------------------------------------------------

async def _llm_rerank(query: str, candidates: list[dict]) -> list[dict]:
    """让 LLM 对候选搜索结果按语义相关性打分(0-10)并重排序。"""
    import json as _json

    llm = get_llm_client()
    if not llm.is_available() or not candidates:
        return candidates

    items_to_rank = candidates[:20]
    item_descs: list[str] = []
    for i, c in enumerate(items_to_rank):
        text = c.get("snippet") or c.get("title") or c.get("archive_no") or ""
        item_descs.append(f"{i + 1}. {text[:150]}")

    prompt = (
        f'搜索查询: "{query}"\n\n'
        "以下是候选结果片段，请按与查询的语义相关性打分(0-10):\n"
        + "\n".join(item_descs)
        + '\n\n返回 JSON 数组，按 score 从高到低: [{"index": 1, "score": 8}]\n只返回 JSON。'
    )

    resp = await llm.chat_completion(
        [
            LLMMessage(role="system", content="你是搜索排序专家，输出纯JSON。"),
            LLMMessage(role="user", content=prompt),
        ],
        temperature=0.0,
        response_format={"type": "json_object"},
        timeout_seconds=15,
    )
    parsed = _parse_llm_json_list(resp.content)

    score_map: dict[int, float] = {}
    for item in parsed:
        if isinstance(item, dict) and "index" in item and "score" in item:
            try:
                idx = int(item["index"]) - 1
                if 0 <= idx < len(items_to_rank):
                    score_map[idx] = float(item["score"])
            except (ValueError, TypeError):
                continue

    scored = [(i, score_map.get(i, -1)) for i in range(len(items_to_rank))]
    scored.sort(key=lambda x: x[1], reverse=True)
    reranked = [items_to_rank[i] for i, _ in scored]
    reranked.extend(candidates[20:])
    return reranked


# ---------------------------------------------------------------------------
# Feature: 文档分类自动化
# ---------------------------------------------------------------------------

async def ai_classify_documents(
    db: AsyncSession,
    *,
    batch_id: str,
    tenant_id: str,
) -> dict[str, Any]:
    """AI 文档分类 — 基于 OCR 内容自动建议文种、主题和存放路径。"""
    import json as _json

    llm = get_llm_client()
    if not llm.is_available():
        return {"batch_id": batch_id, "classifications": [], "total": 0,
                "error": "LLM 服务未配置"}

    doc_versions = (await db.execute(
        select(DocVersion).where(
            DocVersion.batch_id == batch_id,
            DocVersion.is_current.is_(True),
        ).order_by(DocVersion.sort_index)
    )).scalars().all()

    if not doc_versions:
        return {"batch_id": batch_id, "classifications": [], "total": 0}

    doc_items: list[dict[str, str]] = []
    for dv in doc_versions[:30]:
        meta = dict(dv.metadata_json or {})
        page_ids = list(dv.page_ids_json or [])

        ocr_snippet = ""
        if page_ids:
            rows = (await db.execute(
                select(PageRecord.ocr_text)
                .where(PageRecord.page_id.in_(page_ids[:2]))
                .order_by(PageRecord.page_index)
            )).scalars().all()
            parts = [t[:400] for t in rows if t]
            ocr_snippet = "\n".join(parts)[:600]

        doc_items.append({
            "doc_id": dv.doc_id,
            "title": meta.get("title", ""),
            "doc_no": meta.get("doc_no", ""),
            "ocr_snippet": ocr_snippet,
        })

    doc_descs = []
    for i, item in enumerate(doc_items):
        doc_descs.append(
            f"文档{i + 1}: 题名=\"{item['title'] or '未知'}\" "
            f"文号=\"{item['doc_no'] or '无'}\"\n"
            f"内容: {item['ocr_snippet'][:300]}"
        )

    prompt = (
        "你是档案管理专家。根据以下文档内容为每个文档推荐分类。\n\n"
        "可选文种: 通知, 请示, 报告, 批复, 决定, 函, 纪要, 方案, 规章, 合同, "
        "制度, 计划, 总结, 简报, 其他\n"
        "可选主题: 行政管理, 人事管理, 财务管理, 党群工作, 科研技术, "
        "基建工程, 设备管理, 安全生产, 法务合规, 综合事务\n\n"
        + "\n\n".join(doc_descs)
        + "\n\n返回 JSON 数组: "
        '[{"doc_index": 1, "doc_kind": "通知", "subject": "行政管理", '
        '"folder": "行政管理/通知", "reason": "简短理由"}]\n'
        "只返回 JSON。"
    )

    try:
        resp = await llm.chat_completion(
            [
                LLMMessage(role="system", content="你是档案分类专家，输出纯JSON。"),
                LLMMessage(role="user", content=prompt),
            ],
            temperature=0.1,
            response_format={"type": "json_object"},
            timeout_seconds=30,
        )
        parsed = _parse_llm_json_list(resp.content)

        classifications: list[dict[str, str]] = []
        for item in parsed:
            if not isinstance(item, dict):
                continue
            di = item.get("doc_index")
            if di is None:
                continue
            try:
                idx = int(di) - 1
            except (ValueError, TypeError):
                continue
            if 0 <= idx < len(doc_items):
                classifications.append({
                    "doc_id": doc_items[idx]["doc_id"],
                    "title": doc_items[idx]["title"],
                    "doc_kind": str(item.get("doc_kind", "")).strip(),
                    "subject": str(item.get("subject", "")).strip(),
                    "folder": str(item.get("folder", "")).strip(),
                    "reason": str(item.get("reason", "")).strip(),
                })

        return {
            "batch_id": batch_id,
            "classifications": classifications,
            "total": len(classifications),
            "model": resp.model,
        }
    except Exception as e:
        logger.exception("AI classify documents failed")
        return {"batch_id": batch_id, "classifications": [], "total": 0,
                "error": str(e)}


# ---------------------------------------------------------------------------
# Feature: OCR 纠错
# ---------------------------------------------------------------------------

async def correct_page_ocr(
    db: AsyncSession,
    *,
    page_id: str,
) -> dict[str, Any]:
    """AI OCR 纠错 — 利用 LLM 修正单页识别错误。"""
    import json as _json

    page = (await db.execute(
        select(PageRecord).where(PageRecord.page_id == page_id)
    )).scalar_one_or_none()

    if not page:
        return {"page_id": page_id, "error": "page_not_found"}

    ocr_text = page.ocr_text or ""
    if not ocr_text.strip():
        return {"page_id": page_id, "original": "", "corrected": "",
                "changes": [], "has_changes": False}

    llm = get_llm_client()
    if not llm.is_available():
        return {"page_id": page_id, "error": "LLM 服务未配置"}

    text_to_correct = ocr_text[:3000]
    doc_type_hint = f"版面类型: {page.layout_type}" if page.layout_type else ""

    prompt = (
        "你是 OCR 纠错专家。以下文本来自中文档案文件的 OCR 识别结果，可能包含识别错误。\n"
        "请纠正明显的 OCR 错误（形近字混淆如己→已、末→未，断字粘字，标点错误等），"
        "但不要改变原文含义和格式。只纠正确定的错误，不确定的保持原样。\n\n"
        + (f"{doc_type_hint}\n\n" if doc_type_hint else "")
        + f"OCR 原文:\n---\n{text_to_correct}\n---\n\n"
        "返回 JSON:\n"
        '{"corrected_text": "完整纠正后文本", '
        '"changes": [{"original": "错误片段", "corrected": "正确片段", '
        '"reason": "错误类型"}]}\n'
        "如果没有错误，corrected_text 与原文相同，changes 为空数组。"
    )

    try:
        resp = await llm.chat_completion(
            [
                LLMMessage(role="system", content="你是专业的 OCR 纠错专家，输出纯JSON。"),
                LLMMessage(role="user", content=prompt),
            ],
            temperature=0.0,
            response_format={"type": "json_object"},
            timeout_seconds=30,
        )
        parsed = _json.loads(resp.content.strip())
        corrected = str(parsed.get("corrected_text", text_to_correct))
        changes = parsed.get("changes", [])
        if not isinstance(changes, list):
            changes = []

        if len(ocr_text) > 3000:
            corrected += ocr_text[3000:]

        return {
            "page_id": page_id,
            "batch_id": page.batch_id,
            "page_index": page.page_index,
            "original": ocr_text,
            "corrected": corrected,
            "changes": [
                {
                    "original": str(c.get("original", "")),
                    "corrected": str(c.get("corrected", "")),
                    "reason": str(c.get("reason", "")),
                }
                for c in changes if isinstance(c, dict)
            ],
            "has_changes": corrected.rstrip() != ocr_text.rstrip(),
            "model": resp.model,
        }
    except Exception as e:
        logger.exception("AI OCR correction failed")
        return {"page_id": page_id, "error": str(e)}


async def apply_ocr_correction(
    db: AsyncSession,
    *,
    page_id: str,
    corrected_text: str,
) -> dict[str, Any]:
    """应用 OCR 纠错结果 — 更新 PageRecord.ocr_text。"""
    page = (await db.execute(
        select(PageRecord).where(PageRecord.page_id == page_id)
    )).scalar_one_or_none()

    if not page:
        return {"page_id": page_id, "applied": False, "error": "page_not_found"}

    page.ocr_text = corrected_text
    await db.commit()
    return {"page_id": page_id, "applied": True}
