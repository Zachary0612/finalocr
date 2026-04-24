"""
Draft Pipeline Domain — 草稿轨处理服务。

Develop.md §6（双轨分流 - Draft 轨）和 §10（自动著录与标签）。

负责：
1. 草稿字段提取（rules-first 策略）
2. 四类标签生成（文种/主题/状态/风险）
3. 草稿卷内目录生成（件级目录）
4. 质量评分计算并写入 DocVersion
5. 持久化 DocUnit + DocVersion 到 PostgreSQL
6. 将产物路径记录到 ArtifactFile
"""

from __future__ import annotations

import json
import logging
import re as _re
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 字段提取（混合策略：规则优先 + 候选填充）Develop.md §10
# ---------------------------------------------------------------------------

_PRESERVATION_KEYWORDS = {
    "永久": "permanent",
    "长期": "long_term",
    "30年": "30y",
    "10年": "10y",
    "短期": "short_term",
    "临时": "temp",
}


_YYYYMMDD_RE = _re.compile(r"^(\d{4})(\d{2})(\d{2})$")


def _normalize_date_display(raw: str) -> str:
    """将 extract_fields 返回的日期统一为 '年月日' 中文格式。

    extract_fields 的 _extract_date 返回 YYYYMMDD（如 '20240618'），
    而 _extract_from_table_data 可能返回原始文本（如 '2024年6月18日'）。
    统一为 'YYYY年M月D日' 方便前端和 Excel 显示。
    """
    if not raw:
        return ""
    m = _YYYYMMDD_RE.match(raw.strip())
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        return f"{y}年{mo}月{d}日"
    return raw  # 已经是中文格式或其他格式，直接透传


def extract_draft_metadata(
    doc: dict[str, Any],
    pages: list[dict[str, Any]],
    policy_rules: dict[str, Any],
) -> dict[str, Any]:
    """
    提取草稿件著录字段（Develop.md §10 混合策略）。

    核心策略：委托给 excel_export.extract_fields 统一计分引擎，该引擎利用
    结构化 OCR 数据（region type / y_ratio / page_index）进行多维度评分，
    包括：
    - 题名：相邻标题行组合、关键词加分、组织名+动词短语合并
    - 文号：标准公文文号 + 期刊式文号（如 "2024年第13期"），首页/顶部加分
    - 日期：印发/发布/签发日期优先，尾页底部加分，会议日期降权
    - 责任者：印发单位检测（相邻 footer 印发行）、盖章/甲方/落款加分
    - 密级：密级标签 + 关键词
    - 表格数据覆盖：归档页/公文处理单结构化字段自动识别

    档号优先级：extract_fields(文件名/路径) > doc 已携带 > OCR 候选
    """
    from app.domains.archive.archive_no_utils import (
        extract_archive_no,
        archive_no_to_storage_path,
    )
    from app.services.excel_export import extract_fields

    page_ids = doc.get("page_ids") or []
    page_id_set = set(page_ids)
    doc_pages = [p for p in pages if p.get("page_id") in page_id_set]
    page_count = len(page_ids)
    filename = doc.get("filename") or doc.get("source_filename") or ""
    file_path = doc.get("file_path") or doc.get("source_path") or ""

    # --- 构建 extract_fields 输入 ---
    # 合并所有页面的 OCR 纯文本（用页分隔符连接，extract_fields 会跳过分隔行）
    text_parts: list[str] = []
    for i, p in enumerate(doc_pages):
        t = (p.get("ocr_text") or "").strip()
        if i > 0:
            text_parts.append(f"--- 第 {i + 1} 页 ---")
        if t:
            text_parts.append(t)
    full_text = "\n".join(text_parts)

    # 合并所有页面的结构化 OCR 数据（每页一个 dict，含 regions/lines）
    result_json = [p.get("ocr_blocks") or {} for p in doc_pages]

    # --- 调用通用字段提取（计分策略） ---
    fields = extract_fields(
        filename, full_text, result_json, page_count, file_path=file_path
    )

    title_val = fields.get("题名", "")
    date_val = _normalize_date_display(fields.get("日期", ""))
    doc_no_val = fields.get("文号", "")
    responsible_val = fields.get("责任者", "")
    classification_val = fields.get("密级", "")

    # --- 档号：优先级 extract_fields > doc 已携带 > OCR 候选 ---
    archive_no_val = fields.get("档号", "")
    if not archive_no_val:
        archive_no_val = str(doc.get("archive_no") or "").strip()
    if not archive_no_val:
        archive_no_val = extract_archive_no(filename, file_path)
    if not archive_no_val:
        for p in doc_pages:
            ocr_nos = (p.get("candidates") or {}).get("archive_nos", [])
            if ocr_nos:
                archive_no_val = ocr_nos[0]
                break

    storage_path_val = (
        fields.get("存放路径", "")
        or archive_no_to_storage_path(archive_no_val)
    )

    # 保存期限：走规则自动判定 (Develop.md §12 业务共识)
    preservation_period = _infer_preservation_period(
        doc.get("doc_type_guess", ""), title_val, policy_rules, doc_no=doc_no_val
    )

    return {
        "title": title_val,
        "date": date_val,
        "doc_no": doc_no_val,
        "page_count": page_count,
        "preservation_period": preservation_period,
        "responsible_party": responsible_val,
        "archive_no": archive_no_val,
        "storage_path": storage_path_val,
        "classification": classification_val,
        "_needs_review": not title_val,
        "_candidates_raw": (doc_pages[0].get("candidates") or {}) if doc_pages else {},
    }


# Opt 3：doc_no 前缀 → 保存期限的默认映射（业务约定）
_DOC_NO_PREFIX_PERIOD: dict[str, str] = {
    "国办发": "permanent",
    "国发": "permanent",
    "国函": "long_term",
    "厅字": "long_term",
    "委发": "long_term",
    "通知": "10y",
    "备案": "10y",
}


def _infer_preservation_period(
    doc_type: str,
    title: str,
    policy_rules: dict[str, Any],
    doc_no: str = "",
) -> str:
    """
    基于规则快照自动判定保存期限（Develop.md §12 业务共识）。

    Opt 3：优先匹配 policy_rules.doc_no_period_rules（文号前缀 → 期限），
    其次走关键字匹配，最后回退 pending_review。
    """
    rules = (policy_rules or {}).get("preservation_rules", {})
    combined = f"{doc_type} {title}".lower()

    # Opt 3a：policy_rules 中配置的文号前缀规则优先
    doc_no_rules: dict[str, str] = (policy_rules or {}).get(
        "doc_no_period_rules", {}
    )
    merged_prefix_rules = {**_DOC_NO_PREFIX_PERIOD, **doc_no_rules}  # policy 覆盖默认
    for prefix, period in merged_prefix_rules.items():
        if doc_no.startswith(prefix):
            return period

    # Opt 3b：通用关键字匹配（题名 / 文种）
    for keyword, period in _PRESERVATION_KEYWORDS.items():
        if keyword in combined:
            return period

    # Opt 3c：policy_rules.preservation_rules 兜底
    for doc_type_key, period in rules.items():
        if doc_type_key.lower() in combined:
            return period

    return "pending_review"


# ---------------------------------------------------------------------------
# 标签生成（Develop.md §10 四类标签）
# ---------------------------------------------------------------------------

_DOC_KIND_KEYWORDS: dict[str, list[str]] = {
    "通知": ["通知", "公告"],
    "请示": ["请示", "请求"],
    "报告": ["报告", "汇报"],
    "批复": ["批复", "批准", "同意"],
    "决定": ["决定", "决议"],
    "函": ["函", "复函"],
}

_RISK_KEYWORDS = ["紧急", "保密", "秘密", "机密", "绝密", "退回", "撤销"]


def generate_draft_tags(
    doc: dict[str, Any],
    pages: list[dict[str, Any]],
) -> list[str]:
    """
    生成四类标签（Develop.md §10，§12）：
      文种标签 / 主题标签 / 状态标签 / 风险标签
    """
    page_ids = doc.get("page_ids") or []
    page_id_set = set(page_ids)
    combined_text = " ".join(
        p.get("ocr_text") or "" for p in pages if p.get("page_id") in page_id_set
    )

    tags: list[str] = []

    # 1. 文种标签
    for doc_kind, keywords in _DOC_KIND_KEYWORDS.items():
        if any(kw in combined_text for kw in keywords):
            tags.append(f"文种:{doc_kind}")
            break

    # 2. 主题标签（Opt 2：优先按 policy_rules.subject_categories 关键词匹配）
    meta = doc.get("metadata_json") or {}
    title = meta.get("title") or ""
    subject_categories: list[str] = (doc.get("_policy_rules") or {}).get(
        "subject_categories", []
    )
    matched_subject: str = ""
    for category in subject_categories:
        if category in combined_text or (title and category in title):
            matched_subject = category
            break
    if not matched_subject and title:
        matched_subject = title[:8]  # 回退：取题名前 8 字作为主题
    if matched_subject:
        tags.append(f"主题:{matched_subject}")

    # 3. 状态标签
    doc_status = doc.get("status") or "draft"
    tags.append(f"状态:{doc_status}")

    # 4. 风险标签
    for kw in _RISK_KEYWORDS:
        if kw in combined_text:
            tags.append(f"风险:{kw}")

    return tags


# ---------------------------------------------------------------------------
# 草稿目录生成（Develop.md §11）
# ---------------------------------------------------------------------------

def build_draft_catalog(
    draft_docs: list[dict[str, Any]],
    batch_id: str,
    tenant_id: str,
) -> dict[str, Any]:
    """
    生成草稿卷内目录结构。

    返回 catalog dict（后续序列化为 JSON 存 MinIO）。
    """
    entries = []
    for i, doc in enumerate(draft_docs):
        meta = doc.get("metadata_json") or {}
        entries.append(
            {
                "order": i + 1,
                "tmp_doc_id": doc.get("tmp_doc_id", ""),
                "title": meta.get("title", ""),
                "date": meta.get("date", ""),
                "doc_no": meta.get("doc_no", ""),
                "page_count": meta.get("page_count", 0),
                "start_page": doc.get("start_page", 0),
                "end_page": doc.get("end_page", 0),
                "confidence": doc.get("confidence", 0.0),
                "status": doc.get("status", "draft"),
                "preservation_period": meta.get("preservation_period", ""),
                "tags": doc.get("tags", []),
            }
        )

    return {
        "batch_id": batch_id,
        "tenant_id": tenant_id,
        "version": "draft",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "doc_count": len(entries),
        "entries": entries,
    }


async def upload_draft_catalog(
    catalog: dict[str, Any],
    batch_id: str,
    tenant_id: str,
) -> str:
    """
    Opt 6：将草稿目录序列化后上传到 MinIO，返回 storage_uri。

    路径规则：tenant/{tenant_id}/batch/{batch_id}/draft_catalog.json
    """
    import asyncio
    import io

    storage_uri = f"tenant/{tenant_id}/batch/{batch_id}/draft_catalog.json"
    catalog_bytes = json.dumps(catalog, ensure_ascii=False, indent=2).encode("utf-8")

    try:
        from app.infrastructure.storage.storage_service import get_storage_client

        client = get_storage_client()
        await asyncio.to_thread(
            client.put_object,
            object_name=storage_uri,
            data=io.BytesIO(catalog_bytes),
            length=len(catalog_bytes),
            content_type="application/json",
        )
        logger.info("draft_catalog uploaded: %s (%d bytes)", storage_uri, len(catalog_bytes))
    except Exception:
        # 回退：写本地临时文件
        import tempfile, os
        tmp = tempfile.NamedTemporaryFile(
            delete=False, suffix="_draft_catalog.json", mode="wb"
        )
        tmp.write(catalog_bytes)
        tmp.close()
        storage_uri = tmp.name
        logger.warning("MinIO upload failed; draft_catalog saved locally: %s", storage_uri)

    return storage_uri


# ---------------------------------------------------------------------------
# 持久化 DocUnit + DocVersion（Develop.md §16.2）
# ---------------------------------------------------------------------------

async def persist_doc_versions(
    db: AsyncSession,
    docs: list[dict[str, Any]],
    batch_id: str,
    tenant_id: str,
    run_id: str,
    quality_scores: dict[str, float],
    *,
    version_type: str = "draft",
    version_no: int = 1,
) -> list[str]:
    """
    将件集合写入 DocUnit + DocVersion 表。

    version_type: "draft" 或 "final"，控制 DocVersion.version_type 和 DocUnit.status。
    version_no:   版本号，draft 默认 1，final 默认 2（避免 doc_version_id 冲突）。

    返回创建的 doc_id 列表。
    """
    from sqlalchemy import select as sa_select, delete as sa_delete
    from app.db.models import DocUnit, DocVersion

    # 清理该批次中不再属于新分件结果的旧 DocUnit/DocVersion（返工重新分件场景）
    new_doc_ids = {doc.get("tmp_doc_id") for doc in docs if doc.get("tmp_doc_id")}
    if new_doc_ids:
        old_units_result = await db.execute(
            sa_select(DocUnit.doc_id).where(
                DocUnit.batch_id == batch_id,
                DocUnit.doc_id.notin_(new_doc_ids),
            )
        )
        stale_ids = [row[0] for row in old_units_result.fetchall()]
        if stale_ids:
            logger.info(
                "Cleaning %d stale doc units for batch_id=%s: %s",
                len(stale_ids), batch_id, stale_ids,
            )
            await db.execute(
                sa_delete(DocVersion).where(DocVersion.doc_id.in_(stale_ids))
            )
            await db.execute(
                sa_delete(DocUnit).where(DocUnit.doc_id.in_(stale_ids))
            )

    unit_status = "final" if version_type == "final" else "draft"
    doc_ids: list[str] = []
    for doc in docs:
        doc_id = doc.get("tmp_doc_id") or f"doc_{uuid4().hex[:12]}"
        doc.setdefault("tmp_doc_id", doc_id)

        # DocUnit：稳定身份
        existing_unit = await db.execute(
            sa_select(DocUnit).where(DocUnit.doc_id == doc_id).limit(1)
        )
        unit = existing_unit.scalar_one_or_none()
        if unit:
            unit.status = unit_status
            unit.current_version = version_no
        else:
            unit = DocUnit(
                doc_id=doc_id,
                batch_id=batch_id,
                tenant_id=tenant_id,
                doc_kind=doc.get("doc_kind", "main"),
                current_version=version_no,
                status=unit_status,
            )
            db.add(unit)

        # 将同件旧版本的 is_current 置 False
        if version_no > 1:
            from sqlalchemy import update as sa_update
            await db.execute(
                sa_update(DocVersion)
                .where(DocVersion.doc_id == doc_id, DocVersion.is_current == True)
                .values(is_current=False)
            )

        # DocVersion：版本快照（upsert — 重试/恢复时安全）
        dv_id = f"dv_{doc_id}_v{version_no}"
        existing_ver = await db.execute(
            sa_select(DocVersion).where(DocVersion.doc_version_id == dv_id).limit(1)
        )
        version = existing_ver.scalar_one_or_none()
        _archive_no = (
            doc.get("archive_no")
            or (doc.get("metadata_json") or {}).get("archive_no")
            or ""
        )
        if version:
            version.version_type = version_type
            version.start_page = doc.get("start_page", 0)
            version.end_page = doc.get("end_page", 0)
            version.page_ids_json = doc.get("page_ids", [])
            version.sort_index = doc.get("sort_index", 0)
            version.archive_no = _archive_no or version.archive_no
            version.metadata_json = doc.get("metadata_json", {})
            version.tags_json = doc.get("tags", [])
            version.confidence_json = doc.get("confidence_json", {})
            version.quality_scores_json = quality_scores
            version.is_current = True
        else:
            version = DocVersion(
                doc_version_id=dv_id,
                doc_id=doc_id,
                batch_id=batch_id,
                version_no=version_no,
                version_type=version_type,
                start_page=doc.get("start_page", 0),
                end_page=doc.get("end_page", 0),
                page_ids_json=doc.get("page_ids", []),
                sort_index=doc.get("sort_index", 0),
                archive_no=_archive_no,
                metadata_json=doc.get("metadata_json", {}),
                tags_json=doc.get("tags", []),
                confidence_json=doc.get("confidence_json", {}),
                quality_scores_json=quality_scores,
                is_current=True,
            )
            db.add(version)
        doc_ids.append(doc_id)

    try:
        await db.commit()
    except Exception:
        await db.rollback()
        logger.exception("Failed to persist %s docs for batch_id=%s", version_type, batch_id)
        raise

    return doc_ids


# ---------------------------------------------------------------------------
# 产物 MinIO 路径（Develop.md §16.4）
# ---------------------------------------------------------------------------

def draft_catalog_storage_uri(tenant_id: str, batch_id: str) -> str:
    return f"tenant/{tenant_id}/batch/{batch_id}/draft/catalog_v1.json"


def draft_pdf_storage_uri(tenant_id: str, batch_id: str) -> str:
    return f"tenant/{tenant_id}/batch/{batch_id}/draft/searchable_v1.pdf"


# ---------------------------------------------------------------------------
# ArtifactFile 登记
# ---------------------------------------------------------------------------

async def register_artifact(
    db: AsyncSession,
    *,
    batch_id: str,
    artifact_type: str,
    storage_uri: str,
    run_id: str,
    doc_id: str | None = None,
) -> str:
    """登记产物到 artifact_files 表（Develop.md §16.2）。"""
    from app.db.models import ArtifactFile

    artifact_id = f"art_{uuid4().hex[:12]}"
    artifact = ArtifactFile(
        artifact_id=artifact_id,
        batch_id=batch_id,
        doc_id=doc_id,
        artifact_type=artifact_type,
        artifact_version=1,
        storage_uri=storage_uri,
        created_by_run_id=run_id,
        upload_status="uploaded",
    )
    db.add(artifact)
    try:
        await db.commit()
    except Exception:
        await db.rollback()
        logger.exception("Failed to register artifact: type=%s batch=%s", artifact_type, batch_id)
        raise
    return artifact_id


# 向后兼容别名
persist_draft_docs = persist_doc_versions
