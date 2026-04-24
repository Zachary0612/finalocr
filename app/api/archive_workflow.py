from __future__ import annotations

import hashlib
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

logger = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete as sa_delete, desc, func as sa_func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.auth import effective_role, require_auth
from app.db.models import (
    AppUser,
    ArchiveRecord,
    ArtifactFile,
    BatchAssignment,
    BatchBoundaryDecision,
    BatchBoundaryFeedback,
    BatchBoundaryTruthTaskMap,
    BatchDocumentGroup,
    BatchPageSequence,
    BatchQAFeedback,
    BatchQARecord,
    BatchRecord,
    BatchTruthDocumentField,
    BatchTruthTaskMap,
    DocUnit,
    DocVersion,
    OCRTask,
    PageRecord,
    PolicySnapshot,
    ReworkTask,
    ReviewActionLog,
    ReviewTask,
    SourceFile,
    Tenant,
    UserNotification,
    WorkflowRun,
    WorkflowCheckpoint,
)
from app.domains.archive.archive_service import resume_archive_workflow
from app.domains.review.review_service import submit_review_result
from app.infrastructure.queue import archive_publisher
from app.infrastructure.queue.archive_publisher import enqueue_workflow_resume, enqueue_workflow_start

router = APIRouter(prefix="/api/archive", tags=["archive-workflow"], dependencies=[Depends(require_auth)])

_BATCH_ID_RE = re.compile(r"[^a-zA-Z0-9_-]+")
_IMAGE_FILE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}


def _rework_reporter_id(task: ReworkTask) -> int | None:
    return task.reported_by_user_id or task.reported_by


def _rework_acceptor_id(task: ReworkTask) -> int | None:
    return task.accepted_by_user_id or task.accepted_by


def _rework_reporter_name(task: ReworkTask, reporter: AppUser | None) -> str | None:
    if reporter:
        return reporter.display_name or reporter.username
    return task.reported_by_username or None


def _rework_acceptor_name(task: ReworkTask, acceptor: AppUser | None) -> str | None:
    if acceptor:
        return acceptor.display_name or acceptor.username
    return task.accepted_by_username or None


def _rework_reporter_lookup_keys(task: ReworkTask, reporter: AppUser | None) -> set[str]:
    keys = {
        str(task.reported_by_username or "").strip().lower(),
        str(reporter.username if reporter else "").strip().lower(),
        str(reporter.display_name if reporter else "").strip().lower(),
    }
    keys.discard("")
    return keys


class BatchCreateRequest(BaseModel):
    name: str | None = None
    policy_snapshot_id: str | None = None
    notes: str | None = None
    custom_fields: list[str] | None = None  # 自定义提取字段列表，如 ["档号","文号","保管期限"]


class BatchStartRequest(BaseModel):
    policy_snapshot_id: str | None = None


class ReviewSubmitRequest(BaseModel):
    decision: str = "approve"
    reason: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    doc_id: str | None = None
    rework: dict[str, Any] | None = Field(default_factory=dict)


class DocMetadataUpdateRequest(BaseModel):
    title: str | None = None
    responsible: str | None = None
    responsible_party: str | None = None
    doc_no: str | None = None
    date: str | None = None
    preservation_period: str | None = None
    archive_no: str | None = None
    storage_path: str | None = None
    tags: list[str] | None = None
    notes: str | None = None


class ArchiveNamingDocConfig(BaseModel):
    """单个文档的档号配置"""
    doc_id: str = Field(..., description="文档 ID")
    fonds_code: str = Field(..., description="全宗代码，如 WS")
    year: str = Field(..., description="年度，如 2024")
    retention_code: str = Field(..., description="保管期限代码：D10(永久)/D30(30年)/D10Y(10年)")


class ArchiveNamingRequest(BaseModel):
    """批量档号命名请求 — 每个文档可独立设置全宗/年度/期限"""
    docs: list[ArchiveNamingDocConfig] = Field(..., description="每个文档的档号配置")


class PolicySnapshotCreateRequest(BaseModel):
    version_tag: str | None = None
    rules_json: dict[str, Any] = Field(default_factory=dict)


class PolicySnapshotUpdateRequest(BaseModel):
    version_tag: str | None = None
    rules_json: dict[str, Any] | None = None


class BatchAssignRequest(BaseModel):
    operator_id: int
    note: str | None = None


class ReviewTaskAssignRequest(BaseModel):
    task_ids: list[str]
    assignee_user_id: int | None = None
    assignee_username: str | None = None
    notes: str | None = None


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc_datetime(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _normalize_affected_scope(scope: dict[str, Any] | None) -> dict[str, Any]:
    normalized = dict(scope or {})
    if normalized.get("regenerate_catalog"):
        normalized.setdefault("invalidate_catalog", True)
    if normalized.get("regenerate_pdf"):
        normalized.setdefault("invalidate_pdf", True)
    if normalized.get("renumber_from_order_index") is not None:
        normalized.setdefault("invalidate_numbering", True)
    return normalized


def _resolve_resume_checkpoint(scope: dict[str, Any]) -> str | None:
    normalized_scope = _normalize_affected_scope(scope)
    if not normalized_scope:
        return None
    from app.domains.rework.invalidation_service import earliest_invalidated_stage

    return earliest_invalidated_stage(normalized_scope)


async def _enqueue_review_resume_if_ready(
    db: AsyncSession,
    *,
    task: ReviewTask,
    review_result: dict[str, Any],
) -> bool:
    run_id = str(task.run_id or "").strip()
    if not run_id:
        return False

    workflow_run = (
        await db.execute(select(WorkflowRun).where(WorkflowRun.run_id == run_id).limit(1))
    ).scalar_one_or_none()
    if not workflow_run:
        return False
    if str(workflow_run.run_status or "").lower() != "running":
        return False
    if str(workflow_run.current_stage or "").strip().lower() != "resume_from_review":
        return False

    from app.domains.rework.invalidation_service import build_affected_scope_from_review

    affected_scope = _normalize_affected_scope(build_affected_scope_from_review(review_result))
    await enqueue_workflow_resume(
        run_id=run_id,
        batch_id=task.batch_id,
        reason="review_submitted",
        affected_scope=affected_scope,
        resume_from_checkpoint=_resolve_resume_checkpoint(affected_scope),
        review_result=review_result,
    )
    return True


def _role(current: dict[str, Any]) -> str:
    return effective_role(current)


def _is_platform_admin(current: dict[str, Any]) -> bool:
    return _role(current) == "admin"


def _is_tenant_admin(current: dict[str, Any]) -> bool:
    return _role(current) == "tenant_admin"


def _is_operator_only(current: dict[str, Any]) -> bool:
    """普通操作员（非管理员）——只能看到自己创建的或分配给自己的批次。"""
    role = _role(current)
    if role in ("admin", "tenant_admin"):
        return False
    caps = str(current.get("capabilities") or "")
    return "operator" in caps


def _tenant_id(current: dict[str, Any]) -> str:
    return str(current.get("tenant_id") or "default")


def _normalize_status(value: str | None) -> str:
    normalized = str(value or "").strip().lower()
    if normalized in {"pending", "draft", "none"}:
        return "pending"
    if normalized in {"running", "processing", "claimed", "accepted", "in_rework", "in_review"}:
        return "processing"
    if normalized in {"done", "resolved", "submitted", "completed", "archived"}:
        return "done"
    if normalized in {"failed", "error"}:
        return "failed"
    if normalized in {"rejected", "cancelled"}:
        return "rejected"
    return normalized or "pending"


def _normalize_review_filter(value: str | None) -> set[str]:
    normalized = str(value or "").strip().lower()
    if normalized in {"", "all"}:
        return set()
    if normalized == "human_review":
        return {"pending", "claimed"}
    if normalized == "pending":
        return {"pending"}
    if normalized == "processing":
        return {"claimed"}
    if normalized == "done":
        return {"submitted", "resolved"}
    if normalized == "rejected":
        return {"rejected"}
    if normalized == "failed":
        return {"failed"}
    return {normalized}


def _normalize_review_type(value: str | None) -> str:
    normalized = str(value or "").strip().lower()
    aliases = {
        "boundary_review": "boundary",
        "metadata_review": "metadata",
        "order_review": "ordering",
        "ordering_review": "ordering",
    }
    return aliases.get(normalized, normalized)


def _normalize_issue_type(value: str | None) -> str:
    normalized = str(value or "").strip().lower()
    mapping = {
        "boundary_error": "boundary",
        "metadata_error": "metadata",
        "ordering_error": "ordering",
        "missing_page": "boundary",
        "pdf_quality": "other",
    }
    return mapping.get(normalized, normalized or "other")


async def _make_batch_id(db: AsyncSession, current: dict[str, Any], custom_name: str | None = None) -> str:
    """生成批次ID：display_name-YY-MM-DD-NNN（如 zhangsan-26-04-23-001）
    
    如果提供了 custom_name，则用作前缀替代自动的用户名。
    """
    from zoneinfo import ZoneInfo
    now = datetime.now(ZoneInfo("Asia/Shanghai"))
    date_str = now.strftime("%y-%m-%d")

    if custom_name and custom_name.strip():
        # 用户自定义名称作为前缀
        creator_slug = re.sub(r"[^\w\u4e00-\u9fff]", "", custom_name.strip())[:20] or "user"
    else:
        # 解析创建人名称：优先 display_name，其次 username
        user_id = current.get("user_id")
        username = str(current.get("username") or "system").strip()
        creator_name = username
        if user_id:
            user_row = (await db.execute(select(AppUser).where(AppUser.id == int(user_id)).limit(1))).scalar_one_or_none()
            if user_row and user_row.display_name:
                creator_name = user_row.display_name.strip()
        # 清理名称中的特殊字符，只保留中英文、数字、下划线
        creator_slug = re.sub(r"[^\w\u4e00-\u9fff]", "", creator_name)[:20] or "user"

    # 查询该用户当天已有的批次数量，计算序号
    prefix = f"{creator_slug}-{date_str}-"
    existing = (await db.execute(
        select(BatchRecord.batch_id).where(BatchRecord.batch_id.like(f"{prefix}%"))
    )).scalars().all()
    max_seq = 0
    for bid in existing:
        tail = bid[len(prefix):]
        if tail.isdigit():
            max_seq = max(max_seq, int(tail))
    seq = max_seq + 1
    return f"{prefix}{seq:03d}"


def _matches_keyword(values: list[Any], keyword: str) -> bool:
    lowered = keyword.strip().lower()
    if not lowered:
        return True
    return any(lowered in str(value or "").lower() for value in values)


def _paginate(items: list[dict[str, Any]], page: int, page_size: int) -> dict[str, Any]:
    safe_page = max(1, page)
    safe_page_size = max(1, page_size)
    start = (safe_page - 1) * safe_page_size
    end = start + safe_page_size
    return {"items": items[start:end], "total": len(items)}


async def _users_by_id(db: AsyncSession, user_ids: list[int]) -> dict[int, AppUser]:
    unique_ids = sorted({user_id for user_id in user_ids if user_id})
    if not unique_ids:
        return {}
    users = (await db.execute(select(AppUser).where(AppUser.id.in_(unique_ids)))).scalars().all()
    return {user.id: user for user in users}


async def _policies_by_snapshot_id(
    db: AsyncSession, snapshot_ids: list[str], tenant_id: str | None = None
) -> dict[str, PolicySnapshot]:
    unique_ids = sorted({snapshot_id for snapshot_id in snapshot_ids if snapshot_id})
    if not unique_ids:
        return {}
    stmt = select(PolicySnapshot).where(PolicySnapshot.snapshot_id.in_(unique_ids))
    if tenant_id is not None:
        stmt = stmt.where(PolicySnapshot.tenant_id == tenant_id)
    snapshots = (await db.execute(stmt)).scalars().all()
    return {snapshot.snapshot_id: snapshot for snapshot in snapshots}


async def _latest_runs_by_batch(
    db: AsyncSession, batch_ids: list[str], tenant_id: str | None = None
) -> dict[str, WorkflowRun]:
    unique_ids = sorted({batch_id for batch_id in batch_ids if batch_id})
    if not unique_ids:
        return {}
    stmt = select(WorkflowRun).where(WorkflowRun.batch_id.in_(unique_ids))
    if tenant_id is not None:
        stmt = stmt.where(WorkflowRun.tenant_id == tenant_id)
    runs = (await db.execute(stmt.order_by(desc(WorkflowRun.created_at)))).scalars().all()
    grouped: dict[str, WorkflowRun] = {}
    for run in runs:
        grouped.setdefault(run.batch_id, run)
    return grouped


async def _source_counts_by_batch(
    db: AsyncSession, batch_ids: list[str], tenant_id: str | None = None
) -> dict[str, int]:
    unique_ids = sorted({batch_id for batch_id in batch_ids if batch_id})
    if not unique_ids:
        return {}
    sf_stmt = select(SourceFile).where(SourceFile.batch_id.in_(unique_ids))
    ocr_stmt = select(OCRTask).where(OCRTask.batch_id.in_(unique_ids))
    if tenant_id is not None:
        sf_stmt = sf_stmt.where(SourceFile.tenant_id == tenant_id)
        ocr_stmt = ocr_stmt.where(OCRTask.tenant_id == tenant_id)
    rows = (await db.execute(sf_stmt)).scalars().all()
    counts: dict[str, int] = {}
    for row in rows:
        counts[row.batch_id] = counts.get(row.batch_id, 0) + 1
    task_rows = (await db.execute(ocr_stmt)).scalars().all()
    task_counts: dict[str, int] = {}
    for row in task_rows:
        task_counts[row.batch_id] = task_counts.get(row.batch_id, 0) + 1
    for batch_id, task_count in task_counts.items():
        counts[batch_id] = max(counts.get(batch_id, 0), task_count)
    return counts


def _normalize_result_page_list(result_json: Any) -> list[dict[str, Any]]:
    if isinstance(result_json, list):
        return [page for page in result_json if isinstance(page, dict)]
    if isinstance(result_json, dict):
        return [result_json]
    return []


def _extract_result_page_text(page: dict[str, Any]) -> str:
    lines = page.get("lines") if isinstance(page.get("lines"), list) else []
    texts = [str(line.get("text") or "").strip() for line in lines if isinstance(line, dict)]
    normalized = [text for text in texts if text]
    if normalized:
        return "\n".join(normalized)

    regions = page.get("regions") if isinstance(page.get("regions"), list) else []
    region_texts = [str(region.get("content") or "").strip() for region in regions if isinstance(region, dict)]
    normalized_regions = [text for text in region_texts if text]
    return "\n".join(normalized_regions)


def _infer_result_page_layout(page: dict[str, Any]) -> str | None:
    regions = page.get("regions") if isinstance(page.get("regions"), list) else []
    types = {
        str(region.get("type") or "").strip().lower()
        for region in regions
        if isinstance(region, dict) and str(region.get("type") or "").strip()
    }
    if not types:
        return "text" if _extract_result_page_text(page) else None
    if len(types) == 1:
        return next(iter(types))
    return "mixed"


def _page_image_url(batch_id: str, page_id: str, variant: str | None = None) -> str:
    suffix = f"?variant={variant}" if variant else ""
    return f"/api/archive/batches/{batch_id}/pages/{page_id}/image{suffix}"


def _coerce_regions(raw: Any) -> list[dict[str, Any]]:
    return [region for region in (raw or []) if isinstance(region, dict)]


def _coerce_lines(raw: Any) -> list[dict[str, Any]]:
    return [line for line in (raw or []) if isinstance(line, dict)]


def _build_structure_summary(ocr_blocks: dict[str, Any], fallback_layout: str | None) -> dict[str, Any]:
    regions = _coerce_regions(ocr_blocks.get("regions"))
    lines = _coerce_lines(ocr_blocks.get("lines"))
    table_count = 0
    seal_count = 0
    for region in regions:
        region_type = str(region.get("type") or region.get("region_type") or "").strip().lower()
        if "table" in region_type or "表" in region_type:
            table_count += 1
        if any(token in region_type for token in ("seal", "stamp", "印章", "归档章")):
            seal_count += 1
    return {
        "region_count": len(regions),
        "table_count": table_count,
        "seal_count": seal_count,
        "line_count": len(lines),
        "selected_mode": fallback_layout or ("layout" if regions else "ocr_only"),
    }


def _serialize_review_page(*, batch_id: str, index: int, page: PageRecord) -> dict[str, Any]:
    ocr_blocks = dict(page.ocr_blocks_json or {}) if isinstance(page.ocr_blocks_json, dict) else {}
    regions = _coerce_regions(ocr_blocks.get("regions"))
    lines = _coerce_lines(ocr_blocks.get("lines"))
    preview_image_url = _page_image_url(batch_id, page.page_id, "preview") if page.preview_uri else (
        _page_image_url(batch_id, page.page_id, "source") if page.image_uri else None
    )
    source_image_url = _page_image_url(batch_id, page.page_id, "source") if page.image_uri else None
    return {
        "page_no": index + 1,
        "page": index + 1,
        "page_id": page.page_id,
        "text": page.ocr_text or "",
        "rotation": page.rotation or 0,
        "layout_type": page.layout_type or _infer_result_page_layout(ocr_blocks) or None,
        "image_url": preview_image_url or source_image_url,
        "preview_image_url": preview_image_url,
        "source_image_url": source_image_url,
        "preview_uri": page.preview_uri or "",
        "source_uri": page.image_uri or "",
        "ocr_blocks_json": ocr_blocks,
        "ocr_blocks": ocr_blocks,
        "regions": regions,
        "lines": lines,
        "structure_summary": _build_structure_summary(ocr_blocks, page.layout_type),
    }


def _build_workflow_pages_from_ocr_tasks(tasks: list[OCRTask], batch_id: str) -> list[dict[str, Any]]:
    pages: list[dict[str, Any]] = []

    for task in tasks:
        raw_pages = _normalize_result_page_list(task.result_json)
        if not raw_pages and str(task.full_text or "").strip():
            raw_pages = [{
                "page_num": 1,
                "regions": [],
                "lines": [{"line_num": 1, "text": str(task.full_text or "").strip(), "confidence": 1.0, "bbox": []}],
            }]

        for raw_page in raw_pages:
            page_num = int(raw_page.get("page_num") or len(pages) + 1)
            pages.append(
                {
                    "page_id": f"{batch_id}-task-{task.id}-page-{page_num}",
                    "page_index": len(pages),
                    "image_uri": "",
                    "file_path": str(task.file_path or "").strip(),
                    "filename": str(task.filename or "").strip(),
                    "preview_uri": "",
                    "ocr_text": _extract_result_page_text(raw_page),
                    "ocr_blocks": dict(raw_page),
                    "layout_type": _infer_result_page_layout(raw_page),
                }
            )

    return pages


def _build_workflow_pages_from_source_files(source_files: list[SourceFile], batch_id: str) -> list[dict[str, Any]]:
    pages: list[dict[str, Any]] = []
    for source_file in source_files:
        suffix = Path(str(source_file.original_filename or "")).suffix.lower()
        mime_type = str(source_file.mime_type or "").lower()
        if suffix not in _IMAGE_FILE_EXTENSIONS and not mime_type.startswith("image/"):
            continue
        pages.append(
            {
                "page_id": source_file.file_id,
                "page_index": len(pages),
                "image_uri": str(source_file.storage_uri or "").strip(),
                "file_path": str(source_file.storage_uri or "").strip(),
                "filename": str(source_file.original_filename or "").strip(),
                "original_filename": str(source_file.original_filename or "").strip(),
                "preview_uri": "",
                "ocr_text": "",
                "ocr_blocks": {},
                "layout_type": None,
            }
        )
    return pages


async def _resolve_batch_start_inputs(
    db: AsyncSession,
    *,
    batch_id: str,
    tenant_id: str,
) -> tuple[list[dict[str, Any]], list[str], int, str]:
    source_files = (
        await db.execute(
            select(SourceFile)
            .where(SourceFile.batch_id == batch_id, SourceFile.tenant_id == tenant_id)
            .order_by(SourceFile.created_at.asc(), SourceFile.id.asc())
        )
    ).scalars().all()
    source_file_uris = [str(source_file.storage_uri or "").strip() for source_file in source_files if str(source_file.storage_uri or "").strip()]

    tasks = (
        await db.execute(
            select(OCRTask)
            .where(OCRTask.batch_id == batch_id, OCRTask.tenant_id == tenant_id)
            .order_by(OCRTask.created_at.asc(), OCRTask.id.asc())
        )
    ).scalars().all()
    completed_tasks = [
        task
        for task in tasks
        if str(task.status or "").strip().lower() in {"done", "completed"}
        and (_normalize_result_page_list(task.result_json) or str(task.full_text or "").strip())
    ]

    pages = _build_workflow_pages_from_ocr_tasks(completed_tasks, batch_id)
    input_source = "ocr_tasks"
    if not pages:
        pages = _build_workflow_pages_from_source_files(source_files, batch_id)
        input_source = "source_files" if pages else "empty"

    page_count = len(pages)
    if page_count <= 0:
        page_count = sum(max(0, int(source_file.page_count or 0)) for source_file in source_files)
    if page_count <= 0:
        page_count = sum(max(0, int(task.page_count or 0)) for task in completed_tasks)

    return pages, source_file_uris, page_count, input_source


async def _doc_counts_by_batch(
    db: AsyncSession, batch_ids: list[str], tenant_id: str | None = None
) -> tuple[dict[str, int], dict[str, int]]:
    unique_ids = sorted({batch_id for batch_id in batch_ids if batch_id})
    if not unique_ids:
        return {}, {}
    stmt = select(DocUnit).where(DocUnit.batch_id.in_(unique_ids))
    if tenant_id is not None:
        stmt = stmt.where(DocUnit.tenant_id == tenant_id)
    docs = (await db.execute(stmt)).scalars().all()
    total_counts: dict[str, int] = {}
    done_counts: dict[str, int] = {}
    for doc in docs:
        total_counts[doc.batch_id] = total_counts.get(doc.batch_id, 0) + 1
        if str(doc.status or "").lower() in {"final", "archived"}:
            done_counts[doc.batch_id] = done_counts.get(doc.batch_id, 0) + 1
    return total_counts, done_counts


async def _review_counts_by_batch(
    db: AsyncSession, batch_ids: list[str], tenant_id: str | None = None
) -> dict[str, dict[str, int]]:
    unique_ids = sorted({batch_id for batch_id in batch_ids if batch_id})
    if not unique_ids:
        return {}
    stmt = select(ReviewTask).where(ReviewTask.batch_id.in_(unique_ids))
    if tenant_id is not None:
        stmt = stmt.where(ReviewTask.tenant_id == tenant_id)
    tasks = (await db.execute(stmt)).scalars().all()
    grouped: dict[str, dict[str, int]] = {}
    for task in tasks:
        bucket = grouped.setdefault(task.batch_id, {"pending": 0, "claimed": 0, "submitted": 0, "rejected": 0, "resolved": 0, "final_release": 0})
        status_key = str(task.status or "").lower()
        if status_key in bucket:
            bucket[status_key] += 1
        if str(task.task_type or "") == "final_release" and status_key in {"pending", "claimed"}:
            bucket["final_release"] += 1
    return grouped


async def _batch_pdf_urls_by_batch(db: AsyncSession, batch_ids: list[str]) -> dict[str, str]:
    unique_ids = sorted({batch_id for batch_id in batch_ids if batch_id})
    if not unique_ids:
        return {}
    artifacts = (
        await db.execute(
            select(ArtifactFile)
            .where(ArtifactFile.batch_id.in_(unique_ids))
            .order_by(desc(ArtifactFile.created_at))
        )
    ).scalars().all()
    urls: dict[str, str] = {}
    preferred = {"final_searchable_pdf", "draft_searchable_pdf"}
    for artifact in artifacts:
        if artifact.batch_id in urls:
            continue
        if artifact.artifact_type in preferred and artifact.storage_uri:
            urls[artifact.batch_id] = artifact.storage_uri
    return urls


def _format_progress_count(progress: dict[str, Any] | None) -> str | None:
    if not progress:
        return None
    total = progress.get("total")
    completed = progress.get("completed")
    if total in {None, ""}:
        return None
    try:
        total_num = int(total)
        completed_num = int(completed or 0)
    except (TypeError, ValueError):
        return None
    if total_num <= 0:
        return None
    return f"{completed_num}/{total_num}"


def _queue_stage_status(progress: dict[str, Any] | None) -> str:
    normalized = str((progress or {}).get("status") or "").strip().lower()
    if normalized in {"done", "failed", "processing", "pending"}:
        return normalized
    return "pending"


def _queue_workflow_stages(latest_run: WorkflowRun | None) -> list[dict[str, Any]]:
    if not latest_run:
        return []
    queue_progress = dict((latest_run.state_json or {}).get("queue_progress") or {})
    definitions = [
        ("page_preprocess", "页面预处理"),
        ("ocr", "页面 OCR"),
        ("page_features", "页面特征"),
        ("relation_analysis", "关系分析"),
    ]
    stages: list[dict[str, Any]] = []
    for key, label in definitions:
        progress = queue_progress.get(key)
        if not progress:
            continue
        stages.append(
            {
                "name": key,
                "label": label,
                "status": _queue_stage_status(progress),
                "count": _format_progress_count(progress),
            }
        )
    return stages


def _workflow_stages(batch: BatchRecord, latest_run: WorkflowRun | None, review_counts: dict[str, int], total_docs: int, done_docs: int) -> list[dict[str, Any]]:
    review_pending = review_counts.get("pending", 0) + review_counts.get("claimed", 0)
    review_status = "pending" if review_pending else ("done" if review_counts.get("submitted", 0) else "pending")
    if str(batch.review_status or "").lower() in {"pending", "in_review"}:
        review_status = "processing" if review_counts.get("claimed", 0) else "pending"
    if review_pending == 0 and str(batch.review_status or "").lower() == "resolved":
        review_status = "done"

    def stage_status(raw: str | None) -> str:
        normalized = str(raw or "").strip().lower()
        if normalized in {"running", "processing", "blocked", "in_review", "pending"}:
            return "processing" if normalized in {"running", "processing", "in_review"} else "pending"
        if normalized in {"done", "resolved", "completed"}:
            return "done"
        if normalized == "failed":
            return "failed"
        return "pending"

    stages = [
        {"name": "ingest", "label": "批次建立", "status": "done", "count": None},
        *_queue_workflow_stages(latest_run),
        {"name": "draft", "label": "草稿处理", "status": stage_status(batch.draft_status), "count": total_docs or None},
        {"name": "review", "label": "人工审核", "status": review_status, "count": review_pending or None},
        {"name": "final", "label": "正式编目", "status": stage_status(batch.final_status), "count": done_docs or None},
        {"name": "export", "label": "导出归档", "status": stage_status(batch.export_status), "count": None},
    ]
    if latest_run and str(latest_run.run_status or "").lower() == "failed":
        for stage in stages:
            if stage["status"] == "processing":
                stage["status"] = "failed"
                break
    return stages


def _batch_ui_status(batch: BatchRecord, latest_run: WorkflowRun | None, review_counts: dict[str, int]) -> str:
    values = [
        str(batch.status or "").lower(),
        str(batch.draft_status or "").lower(),
        str(batch.final_status or "").lower(),
        str(batch.export_status or "").lower(),
        str(latest_run.run_status or "").lower() if latest_run else "",
    ]
    if "failed" in values:
        return "failed"
    # 返工中：有已驳回的审核任务 + 批次正在重新处理
    has_rejected = review_counts.get("rejected", 0) > 0
    is_reprocessing = any(v in {"processing", "running"} for v in values)
    if has_rejected and is_reprocessing:
        return "rework"
    if review_counts.get("pending", 0) or review_counts.get("claimed", 0) or str(batch.review_status or "").lower() in {"pending", "in_review"}:
        return "review_required"
    if str(batch.final_status or "").lower() == "done" or str(batch.status or "").lower() == "done":
        return "done"
    if any(value in {"processing", "running", "blocked"} for value in values):
        return "processing"
    return "draft"


def _serialize_batch(
    batch: BatchRecord,
    *,
    latest_run: WorkflowRun | None,
    source_count: int,
    total_docs: int,
    done_docs: int,
    review_counts: dict[str, int],
    created_by: str,
    policy_version: str,
    tenant_name: str = "",
) -> dict[str, Any]:
    file_count = source_count or total_docs or batch.page_count or 0
    queue_progress = dict((latest_run.state_json or {}).get("queue_progress") or {}) if latest_run else {}
    return {
        "id": batch.id,
        "batch_id": batch.batch_id,
        "tenant_id": getattr(batch, "tenant_id", None),
        "tenant_name": tenant_name or getattr(batch, "tenant_id", "") or "",
        "status": _batch_ui_status(batch, latest_run, review_counts),
        "file_count": file_count,
        "page_count": batch.page_count,
        "created_at": batch.created_at.isoformat() if batch.created_at else None,
        "updated_at": batch.updated_at.isoformat() if batch.updated_at else None,
        "created_by": created_by,
        "policy_snapshot_id": batch.policy_snapshot_id,
        "policy_snapshot_version": policy_version,
        "draft_status": batch.draft_status,
        "final_status": batch.final_status,
        "review_status": batch.review_status,
        "export_status": batch.export_status,
        "current_stage": latest_run.current_stage if latest_run else None,
        "run_status": latest_run.run_status if latest_run else None,
        "queue_progress": queue_progress,
        "workflow_stages": _workflow_stages(batch, latest_run, review_counts, total_docs, done_docs),
        "total_docs": total_docs,
        "done_docs": done_docs,
        "review_pending": review_counts.get("pending", 0),
        "review_done": review_counts.get("resolved", 0),
        "custom_fields": batch.custom_fields_json,
    }


async def _find_batch(db: AsyncSession, batch_id: str, current: dict[str, Any]) -> BatchRecord | None:
    batch = (
        await db.execute(select(BatchRecord).where(BatchRecord.batch_id == batch_id).limit(1))
    ).scalar_one_or_none()
    if not batch:
        return None
    if not _is_platform_admin(current) and batch.tenant_id != _tenant_id(current):
        return None
    # 操作员只能访问自己创建的或被分配的批次
    if _is_operator_only(current):
        user_id = current.get("user_id")
        if batch.import_user_id != user_id:
            assigned = (await db.execute(
                select(BatchAssignment.id).where(
                    BatchAssignment.batch_id == batch_id,
                    BatchAssignment.operator_id == user_id,
                ).limit(1)
            )).scalar_one_or_none()
            if not assigned:
                return None
    return batch


async def _find_review_task(db: AsyncSession, task_id: str, current: dict[str, Any]) -> ReviewTask | None:
    task: ReviewTask | None = None
    if task_id.isdigit():
        task = (await db.execute(select(ReviewTask).where(ReviewTask.id == int(task_id)).limit(1))).scalar_one_or_none()
    if not task:
        task = (
            await db.execute(select(ReviewTask).where(ReviewTask.review_task_id == task_id).limit(1))
        ).scalar_one_or_none()
    if not task:
        return None
    if not _is_platform_admin(current) and task.tenant_id != _tenant_id(current):
        return None
    return task


async def _find_policy_snapshot(db: AsyncSession, snapshot_id: str, current: dict[str, Any]) -> PolicySnapshot | None:
    snapshot: PolicySnapshot | None = None
    if snapshot_id.isdigit():
        snapshot = (
            await db.execute(select(PolicySnapshot).where(PolicySnapshot.id == int(snapshot_id)).limit(1))
        ).scalar_one_or_none()
    if not snapshot:
        snapshot = (
            await db.execute(select(PolicySnapshot).where(PolicySnapshot.snapshot_id == snapshot_id).limit(1))
        ).scalar_one_or_none()
    if not snapshot:
        return None
    if not _is_platform_admin(current) and snapshot.tenant_id != _tenant_id(current):
        return None
    return snapshot


async def _current_doc_versions_by_batch(db: AsyncSession, batch_id: str) -> dict[str, DocVersion]:
    stmt = select(DocVersion).where(DocVersion.batch_id == batch_id, DocVersion.is_current.is_(True))
    versions = (await db.execute(stmt)).scalars().all()
    return {version.doc_id: version for version in versions}


async def _page_records_by_ids(db: AsyncSession, page_ids: list[str]) -> dict[str, PageRecord]:
    unique_ids = sorted({page_id for page_id in page_ids if page_id})
    if not unique_ids:
        return {}
    pages = (await db.execute(select(PageRecord).where(PageRecord.page_id.in_(unique_ids)))).scalars().all()
    return {page.page_id: page for page in pages}


def _batch_pdf_url_for_storage(storage_uri: str | None) -> str | None:
    if not storage_uri:
        return None
    if storage_uri.startswith("/"):
        return storage_uri
    return storage_uri


def _is_valid_archive_no(value: str) -> bool:
    """判断 archive_no 是否是有效的档号（而非 doc_id / batch_id 等系统 ID）。"""
    if not value:
        return False
    if value.startswith(("batch_", "tmp_", "doc_")):
        return False
    if re.match(r"^[a-f0-9-]{20,}$", value):
        return False
    return True


def _doc_version_confidence(version) -> float | None:
    """Compute an overall confidence score for a DocVersion."""
    qs = version.quality_scores_json or {}
    # Prefer final_readiness_score, fallback to metadata/boundary confidence
    for key in ("final_readiness_score", "metadata_confidence", "boundary_confidence", "ocr_confidence"):
        val = qs.get(key)
        if val is not None:
            return round(float(val), 4)
    # Fallback: average of per-field confidences
    cj = version.confidence_json or {}
    if cj:
        vals = [float(v) for v in cj.values() if v is not None]
        if vals:
            return round(sum(vals) / len(vals), 4)
    return None


async def _serialize_doc_versions(db: AsyncSession, batch_id: str, doc_ids: list[str] | None = None) -> list[dict[str, Any]]:
    from app.domains.archive.archive_no_utils import archive_no_to_storage_path

    versions = await _current_doc_versions_by_batch(db, batch_id)
    selected = list(versions.values())
    if doc_ids is not None:
        selected = [version for version in selected if version.doc_id in set(doc_ids)]
    selected.sort(key=lambda version: (version.sort_index, version.created_at or _utc_now()))
    page_id_pool = [page_id for version in selected for page_id in (version.page_ids_json or [])]
    page_map = await _page_records_by_ids(db, page_id_pool)
    batch_pdf_urls = await _batch_pdf_urls_by_batch(db, [batch_id])
    batch_pdf_url = _batch_pdf_url_for_storage(batch_pdf_urls.get(batch_id))

    # 预加载同批次源文件，用于从文件名推导 archive_path
    source_files = (
        await db.execute(
            select(SourceFile)
            .where(SourceFile.batch_id == batch_id)
            .order_by(SourceFile.created_at)
        )
    ).scalars().all()
    # 构建 page_index → archive_path / source_filename 映射
    _page_idx_to_archive_path: dict[int, str] = {}
    _page_idx_to_source_name: dict[int, str] = {}
    _page_offset = 0
    for sf in source_files:
        ap = _parse_archive_path(sf.original_filename)
        for pi in range(_page_offset, _page_offset + (sf.page_count or 0)):
            _page_idx_to_archive_path[pi] = ap
            _page_idx_to_source_name[pi] = sf.original_filename or ""
        _page_offset += sf.page_count or 0

    def _doc_display_name(version: DocVersion, page_records: list[PageRecord], page_idx_to_source_name: dict[int, str], archive_no: str) -> str:
        # 优先使用源文件名（五级命名格式，如 "WS · 2024 · D30-0156-001.jpg"）
        if page_records:
            first_page_idx = page_records[0].page_index
            source_name = page_idx_to_source_name.get(first_page_idx, "")
            if source_name:
                return source_name
        if archive_no:
            return archive_no
        return f"文档 {version.sort_index + 1}"

    def _doc_source_filename(page_records: list[PageRecord], page_idx_to_source_name: dict[int, str]) -> str:
        if page_records:
            first_page_idx = page_records[0].page_index
            source_name = page_idx_to_source_name.get(first_page_idx, "")
            if source_name:
                return source_name
        return ""

    items: list[dict[str, Any]] = []
    for version in selected:
        metadata = dict(version.metadata_json or {})
        page_ids = list(version.page_ids_json or [])
        page_records = [page_map[page_id] for page_id in page_ids if page_id in page_map]

        # 档号：优先 metadata，过滤掉 doc_id 格式的无效值
        _arch_no = metadata.get("archive_no", "")
        if not _is_valid_archive_no(_arch_no):
            _arch_no = ""

        # 存放路径：优先 metadata，其次从档号推导，最后从源文件名推导
        _storage_path = metadata.get("storage_path", "")
        if not _storage_path and _arch_no:
            _storage_path = archive_no_to_storage_path(_arch_no)
        if not _storage_path and page_records:
            first_page_idx = page_records[0].page_index
            _storage_path = _page_idx_to_archive_path.get(first_page_idx, "")

        items.append(
            {
                "id": version.doc_id,
                "doc_id": version.doc_id,
                "name": metadata.get("title") or _doc_display_name(version, page_records, _page_idx_to_source_name, _arch_no),
                "title": metadata.get("title") or "",
                "filename": _doc_source_filename(page_records, _page_idx_to_source_name),
                "archive_no": _arch_no,
                "storage_path": _storage_path,
                "status": "done" if version.version_type == "final" else "pending",
                "page_count": len(page_ids) or max(0, int(version.end_page or 0) - int(version.start_page or 0) + 1),
                "pages": len(page_ids) or max(0, int(version.end_page or 0) - int(version.start_page or 0) + 1),
                "metadata": {
                    **metadata,
                    "archive_no": _arch_no,
                    "responsible": metadata.get("responsible") or metadata.get("responsible_party") or "",
                    "storage_path": _storage_path,
                },
                "fields": {
                    **metadata,
                    "archive_no": _arch_no,
                    "responsible": metadata.get("responsible") or metadata.get("responsible_party") or "",
                    "storage_path": _storage_path,
                },
                "start_page": version.start_page + 1 if version.start_page is not None else (page_records[0].page_index + 1 if page_records else 1),
                "end_page": version.end_page + 1 if version.end_page is not None else (page_records[-1].page_index + 1 if page_records else 1),
                "pdf_url": f"/api/archive/batches/{batch_id}/source-pdf",
                "preview_url": f"/api/archive/batches/{batch_id}/source-pdf",
                "ocr_pages": [
                    _serialize_review_page(batch_id=batch_id, index=index, page=page)
                    for index, page in enumerate(page_records)
                ],
                "has_page_images": any(page.preview_uri or page.image_uri for page in page_records),
                "confidence": _doc_version_confidence(version),
                "confidence_json": dict(version.confidence_json or {}),
                "risk_level": "medium"
                if not (metadata.get("title") and metadata.get("date"))
                else "",
            }
        )
    return items


def _review_task_item(task: ReviewTask, users: dict[int, AppUser], *, effective_assignee_id: int | None = None, creator: AppUser | None = None) -> dict[str, Any]:
    resolved_id = effective_assignee_id if effective_assignee_id is not None else (task.assignee_user_id or 0)
    assignee = users.get(resolved_id)
    task_type = {
        "boundary": "boundary_review",
        "metadata": "metadata_review",
        "ordering": "order_review",
    }.get(task.task_type, task.task_type)
    return {
        "id": task.review_task_id,
        "review_task_id": task.review_task_id,
        "type": task_type,
        "task_type": task_type,
        "batch_id": task.batch_id,
        "status": _normalize_status(task.status),
        "assignee": assignee.username if assignee else None,
        "assignee_name": (assignee.display_name or assignee.username) if assignee else None,
        "created_by": creator.username if creator else None,
        "created_by_name": (creator.display_name or creator.username) if creator else None,
        "created_at": task.created_at.isoformat() if task.created_at else None,
        "updated_at": task.updated_at.isoformat() if task.updated_at else None,
        "title": task.reason or task.review_task_id,
        "reason": task.reason,
        "confidence": task.confidence,
        "doc_count": len(task.affected_doc_ids_json or []),
    }


def _build_review_result(task: ReviewTask, body: ReviewSubmitRequest) -> dict[str, Any]:
    doc_ids = [doc_id for doc_id in (task.affected_doc_ids_json or []) if doc_id]
    metadata = dict(body.metadata or {})
    decision = str(body.decision or "approve").strip().lower()
    if decision == "reject":
        return {
            "result_type": "boundary_rejected",
            "affected_doc_ids": doc_ids,
            "reason": body.reason or "人工驳回，待返工处理。",
        }

    if task.task_type == "metadata":
        updates = metadata or {}
        field_updates = {doc_id: updates for doc_id in doc_ids} if doc_ids else {}
        return {
            "result_type": "field_corrected",
            "affected_doc_ids": doc_ids,
            "changed_fields": list(updates.keys()),
            "field_updates": field_updates,
        }

    if task.task_type == "ordering":
        return {
            "result_type": "order_adjusted",
            "affected_doc_ids": doc_ids,
            "from_order_index": 0,
        }

    return {
        "result_type": "boundary_confirmed",
        "affected_doc_ids": doc_ids,
    }


async def _create_rework_task(
    db: AsyncSession,
    *,
    current: dict[str, Any],
    batch_id: str,
    record_id: str | None,
    record_version: int | None,
    issue_type: str,
    description: str,
    priority: str,
    rework_level: str,
    affected_scope: dict[str, Any],
) -> ReworkTask:
    resolved_record_version = record_version or 0
    if resolved_record_version <= 0 and record_id:
        latest_rework = (
            await db.execute(
                select(ReworkTask)
                .where(ReworkTask.tenant_id == _tenant_id(current), ReworkTask.affected_scope_json["record_id"].astext == record_id)
                .order_by(desc(ReworkTask.created_at))
                .limit(1)
            )
        ).scalar_one_or_none()
        resolved_record_version = (latest_rework.record_version + 1) if latest_rework and latest_rework.record_version else 1
    elif resolved_record_version <= 0:
        resolved_record_version = 1

    # 返工任务 ID = 原批次 ID（重复时追加 _v2, _v3 …）
    existing_count = (await db.execute(
        select(sa_func.count()).select_from(
            select(ReworkTask.id).where(ReworkTask.batch_id == batch_id)
        )
    )).scalar() or 0
    rework_id = batch_id if existing_count == 0 else f"{batch_id}_v{existing_count + 1}"

    rework = ReworkTask(
        rework_task_id=rework_id,
        batch_id=batch_id,
        tenant_id=_tenant_id(current),
        record_id=record_id,
        record_version=resolved_record_version,
        issue_type=_normalize_issue_type(issue_type),
        affected_scope_json={
            **affected_scope,
            "record_id": record_id,
            "priority": priority,
        },
        description=description.strip(),
        priority=priority,
        reported_by=current.get("user_id"),
        reported_by_user_id=current.get("user_id"),
        reported_by_username=str(current.get("username") or "").strip() or None,
        status="pending",
        rework_level=rework_level or "partial",
    )
    db.add(rework)
    await db.commit()
    await db.refresh(rework)
    return rework


def _rework_task_item(task: ReworkTask, users: dict[int, Any]) -> dict[str, Any]:
    reporter_id = _rework_reporter_id(task)
    acceptor_id = _rework_acceptor_id(task)
    reporter = users.get(reporter_id or 0)
    acceptor = users.get(acceptor_id or 0)
    return {
        "id": task.rework_task_id,
        "rework_task_id": task.rework_task_id,
        "batch_id": task.batch_id,
        "record_id": task.record_id or (task.affected_scope_json or {}).get("record_id"),
        "issue_type": task.issue_type,
        "description": task.description,
        "priority": task.priority or (task.affected_scope_json or {}).get("priority", "normal"),
        "status": _normalize_status(task.status),
        "reported_by": _rework_reporter_name(task, reporter),
        "reported_by_id": reporter_id,
        "accepted_by": _rework_acceptor_name(task, acceptor),
        "accepted_by_id": acceptor_id,
        "rework_level": task.rework_level,
        "affected_scope": dict(task.affected_scope_json or {}),
        "created_at": task.created_at.isoformat() if task.created_at else None,
        "updated_at": task.updated_at.isoformat() if task.updated_at else None,
    }


@router.get("/rework-tasks")
async def list_rework_tasks(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=500),
    status: str | None = None,
    q: str | None = None,
    mine: bool = False,
    reporter: str | None = None,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """返工任务列表（含提报人 / 受理人用户名解析）。"""
    tenant_id = _tenant_id(current)
    stmt = select(ReworkTask).where(ReworkTask.tenant_id == tenant_id).order_by(desc(ReworkTask.created_at))
    if status:
        normalized = _normalize_status(status)
        status_map = {"pending": ["pending"], "processing": ["accepted", "in_rework", "processing", "running"], "done": ["done", "resolved", "closed"], "rejected": ["rejected"]}
        if normalized in status_map:
            stmt = stmt.where(ReworkTask.status.in_(status_map[normalized]))
        else:
            stmt = stmt.where(ReworkTask.status == status)
    tasks = (await db.execute(stmt)).scalars().all()

    my_uid = int(current.get("user_id") or 0)
    if mine and my_uid:
        tasks = [t for t in tasks if _rework_reporter_id(t) == my_uid]

    if q:
        q_lower = q.lower()
        tasks = [
            t for t in tasks
            if q_lower in (t.rework_task_id or "").lower()
            or q_lower in (t.batch_id or "").lower()
            or q_lower in (t.record_id or "").lower()
            or q_lower in (t.description or "").lower()
        ]

    user_ids = list({_rework_reporter_id(t) or 0 for t in tasks} | {_rework_acceptor_id(t) or 0 for t in tasks})
    users = await _users_by_id(db, user_ids)
    if reporter:
        reporter_lower = str(reporter or "").strip().lower()
        tasks = [
            t for t in tasks
            if reporter_lower in _rework_reporter_lookup_keys(t, users.get(_rework_reporter_id(t) or 0))
        ]
    items = [_rework_task_item(t, users) for t in tasks]
    return _paginate(items, page, page_size)


@router.get("/rework-tasks/{task_id}")
async def get_rework_task_detail(
    task_id: str,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    task = (await db.execute(
        select(ReworkTask).where(ReworkTask.rework_task_id == task_id).limit(1)
    )).scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Rework task not found.")
    users = await _users_by_id(db, [_rework_reporter_id(task) or 0, _rework_acceptor_id(task) or 0])
    return _rework_task_item(task, users)


@router.post("/rework-tasks/{task_id}/accept")
async def accept_rework_task_endpoint(
    task_id: str,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """受理返工任务，并触发工作流回退。"""
    task = (await db.execute(
        select(ReworkTask).where(ReworkTask.rework_task_id == task_id).limit(1)
    )).scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Rework task not found.")
    if task.status not in ("pending",):
        raise HTTPException(status_code=400, detail=f"Cannot accept task in status: {task.status}")

    task.status = "accepted"
    task.accepted_by = int(current.get("user_id") or 0) or None
    task.accepted_by_user_id = int(current.get("user_id") or 0) or None
    task.accepted_by_username = str(current.get("username") or "").strip() or None
    await db.commit()

    # 触发工作流返工（回退到受影响的最早步骤）
    batch = (await db.execute(
        select(BatchRecord).where(BatchRecord.batch_id == task.batch_id).limit(1)
    )).scalar_one_or_none()
    if batch:
        try:
            from app.api.internal.workflow import _find_latest_batch_run, _normalize_affected_scope, _resolve_resume_checkpoint
            from app.infrastructure.queue.archive_publisher import enqueue_workflow_rework

            source_run = await _find_latest_batch_run(db, task.batch_id)
            if source_run:
                affected_scope = _normalize_affected_scope(dict(task.affected_scope_json or {}))
                resume_from_checkpoint = _resolve_resume_checkpoint(affected_scope)
                # 已入库的批次（final_status=done）回退到第 6 步（草稿处理）
                if str(batch.final_status or "").lower() == "done":
                    resume_from_checkpoint = "draft_processing"
                batch.status = "processing"
                batch.final_status = "pending"
                batch.draft_status = "running"
                batch.current_version = (batch.current_version or 0) + 1
                await db.commit()

                await enqueue_workflow_rework(
                    run_id=source_run.run_id,
                    batch_id=task.batch_id,
                    tenant_id=task.tenant_id,
                    source_run_id=source_run.run_id,
                    rework_task_id=task.rework_task_id,
                    reason="rework_accepted",
                    rework_level=task.rework_level or "partial",
                    affected_scope=affected_scope,
                    resume_from_checkpoint=resume_from_checkpoint,
                )
                logger.info("Rework accepted: task=%s batch=%s checkpoint=%s", task_id, task.batch_id, resume_from_checkpoint)
        except Exception:
            logger.exception("Failed to trigger workflow rework for task=%s", task_id)

    return {"id": task.rework_task_id, "status": "accepted", "batch_id": task.batch_id}


@router.post("/rework-tasks/{task_id}/reject")
async def reject_rework_task_endpoint(
    task_id: str,
    body: dict[str, Any] | None = None,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """驳回返工任务。"""
    task = (await db.execute(
        select(ReworkTask).where(ReworkTask.rework_task_id == task_id).limit(1)
    )).scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Rework task not found.")
    if task.status not in ("pending",):
        raise HTTPException(status_code=400, detail=f"Cannot reject task in status: {task.status}")

    task.status = "rejected"
    task.accepted_by = int(current.get("user_id") or 0) or None
    task.accepted_by_user_id = int(current.get("user_id") or 0) or None
    task.accepted_by_username = str(current.get("username") or "").strip() or None
    reason = (body or {}).get("reason", "")
    if reason:
        scope = dict(task.affected_scope_json or {})
        scope["reject_reason"] = reason
        task.affected_scope_json = scope
    await db.commit()
    return {"id": task.rework_task_id, "status": "rejected"}


@router.get("/dashboard/stats")
async def get_dashboard_stats(
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    tenant_id = _tenant_id(current)
    is_platform_admin = _is_platform_admin(current)

    batch_stmt = select(BatchRecord).order_by(desc(BatchRecord.created_at))
    review_stmt = select(ReviewTask).order_by(desc(ReviewTask.created_at))
    rework_stmt = select(ReworkTask).order_by(desc(ReworkTask.created_at))
    archive_stmt = select(ArchiveRecord).order_by(desc(ArchiveRecord.created_at))
    policy_stmt = select(PolicySnapshot).order_by(desc(PolicySnapshot.created_at))
    if not is_platform_admin:
        batch_stmt = batch_stmt.where(BatchRecord.tenant_id == tenant_id)
        review_stmt = review_stmt.where(ReviewTask.tenant_id == tenant_id)
        rework_stmt = rework_stmt.where(ReworkTask.tenant_id == tenant_id)
        archive_stmt = archive_stmt.where(ArchiveRecord.tenant_id == tenant_id)
        policy_stmt = policy_stmt.where(PolicySnapshot.tenant_id == tenant_id)

    batches = (await db.execute(batch_stmt)).scalars().all()
    review_tasks = (await db.execute(review_stmt)).scalars().all()
    rework_tasks = (await db.execute(rework_stmt)).scalars().all()
    archive_records = (await db.execute(archive_stmt)).scalars().all()
    policies = (await db.execute(policy_stmt)).scalars().all()

    now_utc = _utc_now()
    today_key = now_utc.date()
    today_batches = [
        batch
        for batch in batches
        if (_as_utc_datetime(batch.created_at) and _as_utc_datetime(batch.created_at).date() == today_key)
    ]
    failed_today = [batch for batch in today_batches if str(batch.status or "").lower() == "failed"]
    my_user_id = current.get("user_id")

    # 计算"我的待处理任务"：包括直接分配给我的 + 通过批次分配给我的
    my_batch_ids: set[str] = set()
    if my_user_id:
        # 我创建的批次
        my_batch_ids |= {b.batch_id for b in batches if b.import_user_id == my_user_id}
        # 分配给我的批次
        my_assigned = (await db.execute(
            select(BatchAssignment.batch_id).where(
                BatchAssignment.operator_id == my_user_id,
                BatchAssignment.tenant_id == tenant_id,
            )
        )).scalars().all()
        my_batch_ids |= {str(bid) for bid in my_assigned}

    my_pending_count = 0
    for task in review_tasks:
        if task.status not in {"pending", "claimed"}:
            continue
        if my_user_id and task.assignee_user_id == my_user_id:
            my_pending_count += 1
        elif task.batch_id in my_batch_ids:
            my_pending_count += 1

    return {
        "tenants": len((await db.execute(select(Tenant))).scalars().all()) if is_platform_admin else None,
        "todayTasks": len(today_batches),
        "processingTasks": len([batch for batch in batches if str(batch.status or "").lower() == "processing"]),
        "failRate": round((len(failed_today) / len(today_batches)) * 100, 1) if today_batches else 0,
        "pendingBatches": len([batch for batch in batches if _batch_ui_status(batch, None, {}) == "draft"]),
        "pendingRelease": len([task for task in review_tasks if task.task_type == "final_release" and task.status in {"pending", "claimed"}]),
        "reworking": len([task for task in rework_tasks if task.status in {"accepted", "in_rework"}]),
        "recentArchived": len([
            record
            for record in archive_records
            if (_as_utc_datetime(record.created_at) and (now_utc - _as_utc_datetime(record.created_at)).days <= 7)
        ]),
        "myReworks": len([task for task in rework_tasks if my_user_id and _rework_reporter_id(task) == my_user_id]),
        "pendingReworks": len([task for task in rework_tasks if task.status in {"pending", "accepted", "in_rework"}]),
        "totalArchived": len(archive_records),
        "myPendingTasks": my_pending_count,
        "boundaryTasks": len([task for task in review_tasks if task.task_type == "boundary" and task.status in {"pending", "claimed"}]),
        "metadataTasks": len([task for task in review_tasks if task.task_type == "metadata" and task.status in {"pending", "claimed"}]),
        "rejectedTasks": len([task for task in rework_tasks if my_user_id and _rework_reporter_id(task) == my_user_id and task.status == "rejected"]),
        "doneBatches": len([batch for batch in batches if str(batch.status or "").lower() == "done"]),
        "policySnapshots": len(policies),
    }


@router.get("/dashboard/admin-stats")
async def get_admin_dashboard_stats(
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """系统管理员仪表盘：丰富的统计数据，包括时间序列、分布、趋势。"""
    if not _is_platform_admin(current):
        raise HTTPException(status_code=403, detail="仅系统管理员可访问")

    from datetime import timedelta
    from collections import Counter, defaultdict

    now_utc = _utc_now()

    # ── 基础数据 ──
    tenants = (await db.execute(select(Tenant))).scalars().all()
    users = (await db.execute(select(AppUser))).scalars().all()
    batches = (await db.execute(select(BatchRecord).order_by(desc(BatchRecord.created_at)))).scalars().all()
    review_tasks = (await db.execute(select(ReviewTask))).scalars().all()
    rework_tasks = (await db.execute(select(ReworkTask))).scalars().all()
    archive_records = (await db.execute(select(ArchiveRecord))).scalars().all()
    ocr_tasks = (await db.execute(select(OCRTask))).scalars().all()
    pages = (await db.execute(select(PageRecord))).scalars().all()

    # ── KPI 顶部卡片 ──
    active_users = len([u for u in users if str(u.status or "").lower() == "active"])
    total_pages_processed = len(pages)
    today_key = now_utc.date()
    today_batches = [b for b in batches if _as_utc_datetime(b.created_at) and _as_utc_datetime(b.created_at).date() == today_key]
    yesterday_key = today_key - timedelta(days=1)
    yesterday_batches = [b for b in batches if _as_utc_datetime(b.created_at) and _as_utc_datetime(b.created_at).date() == yesterday_key]

    # ── 近 7 天每日批次/归档趋势 ──
    daily_batches = defaultdict(int)
    daily_archives = defaultdict(int)
    daily_pages = defaultdict(int)
    for i in range(7):
        d = (today_key - timedelta(days=6 - i))
        daily_batches[d.isoformat()] = 0
        daily_archives[d.isoformat()] = 0
        daily_pages[d.isoformat()] = 0

    for b in batches:
        dt = _as_utc_datetime(b.created_at)
        if dt and (now_utc - dt).days < 7:
            key = dt.date().isoformat()
            if key in daily_batches:
                daily_batches[key] += 1
    for r in archive_records:
        dt = _as_utc_datetime(r.created_at)
        if dt and (now_utc - dt).days < 7:
            key = dt.date().isoformat()
            if key in daily_archives:
                daily_archives[key] += 1
    for p in pages:
        dt = _as_utc_datetime(p.created_at)
        if dt and (now_utc - dt).days < 7:
            key = dt.date().isoformat()
            if key in daily_pages:
                daily_pages[key] += 1

    trend_labels = sorted(daily_batches.keys())
    trend_short_labels = [k[5:] for k in trend_labels]  # MM-DD

    # ── 批次状态分布（饼图） ──
    batch_status_counter = Counter()
    for b in batches:
        s = str(b.status or "unknown").lower()
        batch_status_counter[s] += 1

    status_label_map = {
        "processing": "处理中", "completed": "已完成", "done": "已完成",
        "failed": "失败", "draft": "草稿", "review_required": "待审核",
        "archived": "已归档", "queued": "排队中",
    }
    batch_status_dist = [
        {"label": status_label_map.get(k, k), "value": v, "key": k}
        for k, v in batch_status_counter.most_common(8)
    ]

    # ── 审核任务类型分布 ──
    review_type_counter = Counter()
    for t in review_tasks:
        review_type_counter[t.task_type or "unknown"] += 1

    type_label_map = {
        "boundary": "边界审核", "metadata": "著录审核",
        "ordering": "排序审核", "final_release": "放行审核",
    }
    review_type_dist = [
        {"label": type_label_map.get(k, k), "value": v, "key": k}
        for k, v in review_type_counter.most_common(6)
    ]

    # ── 各租户数据量排名 ──
    tenant_batch_counter = Counter()
    tenant_name_map = {t.id: t.name for t in tenants}
    for b in batches:
        tenant_batch_counter[b.tenant_id] += 1
    tenant_ranking = [
        {"tenant_id": tid, "name": tenant_name_map.get(tid, tid), "count": cnt}
        for tid, cnt in tenant_batch_counter.most_common(10)
    ]

    # ── OCR 状态 ──
    ocr_status_counter = Counter()
    for t in ocr_tasks:
        ocr_status_counter[str(t.status or "unknown").lower()] += 1

    # ── 返工统计 ──
    rework_pending = len([t for t in rework_tasks if t.status in {"pending", "accepted"}])
    rework_in_progress = len([t for t in rework_tasks if t.status in {"in_rework"}])
    rework_done = len([t for t in rework_tasks if t.status in {"resolved", "closed"}])

    # ── 计算存储（OCR task 文件大小估算） ──
    # ── 系统健康 ──
    failed_24h = len([b for b in batches if str(b.status or "").lower() == "failed"
                      and _as_utc_datetime(b.created_at) and (now_utc - _as_utc_datetime(b.created_at)).days < 1])
    total_24h = len([b for b in batches if _as_utc_datetime(b.created_at) and (now_utc - _as_utc_datetime(b.created_at)).days < 1])

    return {
        # KPI
        "tenants": len(tenants),
        "users": len(users),
        "activeUsers": active_users,
        "totalBatches": len(batches),
        "totalArchives": len(archive_records),
        "totalOcrTasks": len(ocr_tasks),
        "totalPages": total_pages_processed,
        "totalReviewTasks": len(review_tasks),
        "totalReworkTasks": len(rework_tasks),
        "todayBatches": len(today_batches),
        "yesterdayBatches": len(yesterday_batches),
        "failRate24h": round((failed_24h / total_24h) * 100, 1) if total_24h else 0,
        "processingBatches": len([b for b in batches if str(b.status or "").lower() == "processing"]),
        "pendingReview": len([t for t in review_tasks if t.status in {"pending", "claimed"}]),
        # 趋势
        "trendLabels": trend_short_labels,
        "trendBatches": [daily_batches[k] for k in trend_labels],
        "trendArchives": [daily_archives[k] for k in trend_labels],
        "trendPages": [daily_pages[k] for k in trend_labels],
        # 分布
        "batchStatusDist": batch_status_dist,
        "reviewTypeDist": review_type_dist,
        "tenantRanking": tenant_ranking,
        # OCR
        "ocrCompleted": ocr_status_counter.get("done", 0) + ocr_status_counter.get("completed", 0),
        "ocrFailed": ocr_status_counter.get("failed", 0),
        "ocrProcessing": ocr_status_counter.get("processing", 0) + ocr_status_counter.get("running", 0),
        # 返工
        "reworkPending": rework_pending,
        "reworkInProgress": rework_in_progress,
        "reworkDone": rework_done,
        # 系统
        "failed24h": failed_24h,
        "total24h": total_24h,
    }


@router.get("/policy-snapshots")
async def list_policy_snapshots(
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    stmt = select(PolicySnapshot).order_by(desc(PolicySnapshot.created_at))
    if not _is_platform_admin(current):
        stmt = stmt.where(PolicySnapshot.tenant_id == _tenant_id(current))
    snapshots = (await db.execute(stmt)).scalars().all()
    items = [
        {
            "id": snapshot.snapshot_id,
            "snapshot_id": snapshot.snapshot_id,
            "version": snapshot.version_tag,
            "created_by": snapshot.created_by,
            "created_at": snapshot.created_at.isoformat() if snapshot.created_at else None,
        }
        for snapshot in snapshots
    ]
    return {"items": items, "total": len(items)}


@router.get("/policy-snapshots/{snapshot_id}")
async def get_policy_snapshot(
    snapshot_id: str,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    snapshot = await _find_policy_snapshot(db, snapshot_id, current)
    if not snapshot:
        raise HTTPException(status_code=404, detail="Policy snapshot not found.")
    return {
        "id": snapshot.snapshot_id,
        "snapshot_id": snapshot.snapshot_id,
        "version": snapshot.version_tag,
        "created_by": snapshot.created_by,
        "created_at": snapshot.created_at.isoformat() if snapshot.created_at else None,
        "rules": snapshot.rules_json or {},
        "rules_json": snapshot.rules_json or {},
    }


@router.get("/batches")
async def list_batches(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=500),
    status_filter: str | None = Query(None, alias="status"),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    tenant_filter: str | None = Query(None, alias="tenant"),
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    stmt = select(BatchRecord).order_by(desc(BatchRecord.created_at))
    if not _is_platform_admin(current):
        stmt = stmt.where(BatchRecord.tenant_id == _tenant_id(current))
    elif tenant_filter:
        # 系统管理员可按租户筛选
        stmt = stmt.where(BatchRecord.tenant_id == tenant_filter)

    # 非管理员（普通操作员/检索员）只能看到自己创建的 + 被分配到自己的批次
    if not _is_platform_admin(current) and not _is_tenant_admin(current):
        user_id = current.get("user_id")
        assigned_stmt = select(BatchAssignment.batch_id).where(
            BatchAssignment.operator_id == user_id,
            BatchAssignment.tenant_id == _tenant_id(current),
        )
        assigned_batch_ids = {
            row[0] for row in (await db.execute(assigned_stmt)).all()
        }
        all_batches = (await db.execute(stmt)).scalars().all()
        batches = [
            b for b in all_batches
            if (user_id is not None and b.import_user_id == user_id) or b.batch_id in assigned_batch_ids
        ]
    else:
        batches = (await db.execute(stmt)).scalars().all()

    batch_ids = [batch.batch_id for batch in batches]
    caller_tenant = None if _is_platform_admin(current) else _tenant_id(current)
    latest_runs = await _latest_runs_by_batch(db, batch_ids, tenant_id=caller_tenant)
    source_counts = await _source_counts_by_batch(db, batch_ids, tenant_id=caller_tenant)
    total_docs, done_docs = await _doc_counts_by_batch(db, batch_ids, tenant_id=caller_tenant)
    review_counts = await _review_counts_by_batch(db, batch_ids, tenant_id=caller_tenant)
    policies = await _policies_by_snapshot_id(db, [batch.policy_snapshot_id or "" for batch in batches], tenant_id=caller_tenant)
    users = await _users_by_id(db, [batch.import_user_id or 0 for batch in batches])

    # 查询租户名称（系统管理员需要看到跨租户信息）
    tenant_names: dict[str, str] = {}
    if _is_platform_admin(current):
        tenant_ids = list({b.tenant_id for b in batches if b.tenant_id})
        if tenant_ids:
            tenants = (await db.execute(
                select(Tenant).where(Tenant.id.in_(tenant_ids))
            )).scalars().all()
            tenant_names = {t.id: t.name for t in tenants}

    # 查询每个批次的分配信息
    assignments_by_batch: dict[str, list[dict]] = {}
    if batch_ids:
        all_assignments = (await db.execute(
            select(BatchAssignment).where(BatchAssignment.batch_id.in_(batch_ids))
        )).scalars().all()
        assign_user_ids = list({a.operator_id for a in all_assignments})
        assign_users = await _users_by_id(db, assign_user_ids) if assign_user_ids else {}
        for a in all_assignments:
            op = assign_users.get(a.operator_id)
            assignments_by_batch.setdefault(a.batch_id, []).append({
                "id": a.id,
                "operator_id": a.operator_id,
                "operator_name": (op.display_name or op.username) if op else "",
            })

    items = []
    for batch in batches:
        item = _serialize_batch(
            batch,
            latest_run=latest_runs.get(batch.batch_id),
            source_count=source_counts.get(batch.batch_id, 0),
            total_docs=total_docs.get(batch.batch_id, 0),
            done_docs=done_docs.get(batch.batch_id, 0),
            review_counts=review_counts.get(batch.batch_id, {}),
            created_by=(users.get(batch.import_user_id or 0).display_name or users.get(batch.import_user_id or 0).username) if users.get(batch.import_user_id or 0) else "",
            policy_version=policies.get(batch.policy_snapshot_id or "").version_tag if policies.get(batch.policy_snapshot_id or "") else "",
            tenant_name=tenant_names.get(batch.tenant_id, ""),
        )
        item["assignments"] = assignments_by_batch.get(batch.batch_id, [])
        items.append(item)

    normalized_status = str(status_filter or "").strip().lower()
    if normalized_status:
        items = [item for item in items if item["status"] == normalized_status]

    if date_from:
        items = [item for item in items if str(item.get("created_at") or "")[:10] >= date_from]
    if date_to:
        items = [item for item in items if str(item.get("created_at") or "")[:10] <= date_to]

    return _paginate(items, page, page_size)


@router.get("/all-tenants")
async def list_all_tenants(
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """系统管理员获取所有租户列表（用于筛选下拉）。"""
    if not _is_platform_admin(current):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="仅系统管理员可查看全部租户。")
    tenants = (await db.execute(
        select(Tenant).order_by(Tenant.name)
    )).scalars().all()
    return {
        "items": [
            {"id": t.id, "name": t.name, "status": t.status}
            for t in tenants
        ],
        "total": len(tenants),
    }


@router.post("/batches", status_code=status.HTTP_201_CREATED)
async def create_batch(
    body: BatchCreateRequest,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    # 系统管理员不允许创建批次，只负责平台管理
    if _is_platform_admin(current):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="系统管理员无权创建批次，请使用租户管理员或操作员账号。")
    batch_id = await _make_batch_id(db, current, custom_name=body.name)

    batch = BatchRecord(
        batch_id=batch_id,
        tenant_id=_tenant_id(current),
        source_type="api",
        import_user_id=current.get("user_id"),
        page_count=0,
        status="pending",
        draft_status="pending",
        final_status="pending",
        review_status="none",
        policy_snapshot_id=body.policy_snapshot_id,
        custom_fields_json=body.custom_fields or None,
    )
    db.add(batch)
    await db.commit()
    await db.refresh(batch)
    return {
        "id": batch.id,
        "batch_id": batch.batch_id,
        "status": "draft",
        "created_at": batch.created_at.isoformat() if batch.created_at else None,
        "policy_snapshot_id": batch.policy_snapshot_id,
        "custom_fields": batch.custom_fields_json,
    }


# ── 批次分配 ────────────────────────────────────────────────────────────────


@router.post("/batches/{batch_id}/assign", status_code=status.HTTP_201_CREATED)
async def assign_batch_to_operator(
    batch_id: str,
    body: BatchAssignRequest,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """租户管理员将批次分配给操作员。"""
    if not (_is_platform_admin(current) or _is_tenant_admin(current)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="只有管理员可以分配批次。")

    batch = await _find_batch(db, batch_id, current)
    if not batch:
        raise HTTPException(status_code=404, detail="批次不存在。")

    # 验证目标操作员存在且属于同一租户
    operator = (await db.execute(
        select(AppUser).where(AppUser.id == body.operator_id).limit(1)
    )).scalar_one_or_none()
    if not operator or (not _is_platform_admin(current) and operator.tenant_id != _tenant_id(current)):
        raise HTTPException(status_code=404, detail="目标操作员不存在或不属于当前租户。")
    if operator.status != "active":
        raise HTTPException(status_code=400, detail="目标操作员未激活。")

    # 检查是否已经分配过
    existing = (await db.execute(
        select(BatchAssignment).where(
            BatchAssignment.batch_id == batch_id,
            BatchAssignment.operator_id == body.operator_id,
        ).limit(1)
    )).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail="该批次已分配给此操作员。")

    assignment = BatchAssignment(
        batch_id=batch_id,
        admin_id=current.get("user_id") or 0,
        operator_id=body.operator_id,
        file_count=batch.page_count or 0,
        note=body.note,
        status="active",
        tenant_id=batch.tenant_id,
    )
    db.add(assignment)

    # 创建通知给被分配的操作员
    await _create_notification(
        db,
        user_id=body.operator_id,
        tenant_id=batch.tenant_id,
        type="batch_assigned",
        title=f"您有新的批次分配：{batch_id}",
        content=f"管理员已将批次 {batch_id} 分配给您处理。",
        link=f"/batches/{batch_id}",
    )

    await db.commit()
    await db.refresh(assignment)
    return {
        "id": assignment.id,
        "batch_id": batch_id,
        "operator_id": body.operator_id,
        "operator_name": operator.display_name or operator.username,
        "status": assignment.status,
        "created_at": assignment.created_at.isoformat() if assignment.created_at else None,
    }


@router.get("/batches/{batch_id}/assignments")
async def list_batch_assignments(
    batch_id: str,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """查询批次的所有分配记录。"""
    batch = await _find_batch(db, batch_id, current)
    if not batch:
        raise HTTPException(status_code=404, detail="批次不存在。")

    assignments = (await db.execute(
        select(BatchAssignment).where(BatchAssignment.batch_id == batch_id)
        .order_by(desc(BatchAssignment.created_at))
    )).scalars().all()

    operator_ids = list({a.operator_id for a in assignments})
    users = await _users_by_id(db, operator_ids)

    items = []
    for a in assignments:
        op = users.get(a.operator_id)
        items.append({
            "id": a.id,
            "batch_id": a.batch_id,
            "operator_id": a.operator_id,
            "operator_name": (op.display_name or op.username) if op else "",
            "admin_id": a.admin_id,
            "note": a.note,
            "status": a.status,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        })
    return {"items": items, "total": len(items)}


@router.delete("/batches/{batch_id}/assign/{assignment_id}")
async def remove_batch_assignment(
    batch_id: str,
    assignment_id: int,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """撤销批次分配。"""
    if not (_is_platform_admin(current) or _is_tenant_admin(current)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="只有管理员可以撤销分配。")

    assignment = (await db.execute(
        select(BatchAssignment).where(
            BatchAssignment.id == assignment_id,
            BatchAssignment.batch_id == batch_id,
        ).limit(1)
    )).scalar_one_or_none()
    if not assignment:
        raise HTTPException(status_code=404, detail="分配记录不存在。")
    if not _is_platform_admin(current) and assignment.tenant_id != _tenant_id(current):
        raise HTTPException(status_code=404, detail="分配记录不存在。")

    await db.delete(assignment)
    await db.commit()
    return {"detail": "分配已撤销。"}


@router.get("/tenant-operators")
async def list_tenant_operators(
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """列出当前租户内有操作员能力的用户（用于分配下拉）。"""
    if not (_is_platform_admin(current) or _is_tenant_admin(current)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权限查看租户操作员列表。")

    stmt = select(AppUser).where(
        AppUser.tenant_id == _tenant_id(current),
        AppUser.status == "active",
    ).order_by(AppUser.id)
    all_users = (await db.execute(stmt)).scalars().all()

    operators = []
    for u in all_users:
        caps = str(u.capabilities or "")
        role = str(u.role or "member")
        if role == "tenant_admin" or "operator" in caps:
            operators.append({
                "id": u.id,
                "username": u.username,
                "display_name": u.display_name or u.username,
                "role": role,
                "capabilities": caps,
            })
    return {"items": operators, "total": len(operators)}


@router.get("/batches/{batch_id}")
async def get_batch(
    batch_id: str,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    batch = await _find_batch(db, batch_id, current)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")

    latest_runs = await _latest_runs_by_batch(db, [batch_id], tenant_id=batch.tenant_id)
    source_counts = await _source_counts_by_batch(db, [batch_id], tenant_id=batch.tenant_id)
    total_docs, done_docs = await _doc_counts_by_batch(db, [batch_id], tenant_id=batch.tenant_id)
    review_counts = await _review_counts_by_batch(db, [batch_id], tenant_id=batch.tenant_id)
    policies = await _policies_by_snapshot_id(db, [batch.policy_snapshot_id or ""], tenant_id=batch.tenant_id)
    users = await _users_by_id(db, [batch.import_user_id or 0])
    # 查询租户名称
    tenant_name = ""
    if _is_platform_admin(current) and batch.tenant_id:
        t = (await db.execute(select(Tenant).where(Tenant.id == batch.tenant_id).limit(1))).scalar_one_or_none()
        if t:
            tenant_name = t.name

    return _serialize_batch(
        batch,
        latest_run=latest_runs.get(batch_id),
        source_count=source_counts.get(batch_id, 0),
        total_docs=total_docs.get(batch_id, 0),
        done_docs=done_docs.get(batch_id, 0),
        review_counts=review_counts.get(batch_id, {}),
        created_by=(users.get(batch.import_user_id or 0).display_name or users.get(batch.import_user_id or 0).username) if users.get(batch.import_user_id or 0) else "",
        policy_version=policies.get(batch.policy_snapshot_id or "").version_tag if policies.get(batch.policy_snapshot_id or "") else "",
        tenant_name=tenant_name,
    )


@router.get("/batches/{batch_id}/status")
async def get_batch_status(
    batch_id: str,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    batch = await get_batch(batch_id, current=current, db=db)
    return {
        "batch_id": batch.get("batch_id"),
        "status": batch.get("status"),
        "current_stage": batch.get("current_stage"),
        "run_status": batch.get("run_status"),
    }


@router.post("/batches/{batch_id}/start")
async def start_batch_workflow(
    batch_id: str,
    body: BatchStartRequest | None = None,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    batch = await _find_batch(db, batch_id, current)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")

    existing_run = (
        await db.execute(
            select(WorkflowRun)
            .where(WorkflowRun.batch_id == batch_id, WorkflowRun.run_status.in_(["running", "done"]))
            .order_by(desc(WorkflowRun.created_at))
            .limit(1)
        )
    ).scalar_one_or_none()
    if existing_run:
        state_json = dict(existing_run.state_json or {})
        if existing_run.run_status == "running" and str(existing_run.current_stage or "") == "ingest_batch":
            has_progress = bool(state_json.get("queue_progress"))
            age_seconds = (datetime.now(timezone.utc) - (existing_run.updated_at or existing_run.created_at)).total_seconds()
            if not has_progress and age_seconds > 120:
                logger.warning(
                    "Detected stale workflow run %s for batch %s (age=%ds, stage=ingest_batch, no queue_progress) — re-enqueueing",
                    existing_run.run_id,
                    batch_id,
                    int(age_seconds),
                )
                pages, source_file_uris, page_count, input_source = await _resolve_batch_start_inputs(
                    db,
                    batch_id=batch_id,
                    tenant_id=batch.tenant_id,
                )
                if not pages and not source_file_uris:
                    raise HTTPException(status_code=400, detail="Batch has no source files or completed OCR task results to start workflow.")
                if not pages:
                    raise HTTPException(status_code=400, detail="Batch inputs are not page-ready yet. Complete OCR first or upload image files before starting workflow.")

                try:
                    batch.page_count = max(int(batch.page_count or 0), int(page_count or 0), len(pages))
                    state_json["submitted_by"] = current.get("username") or state_json.get("submitted_by") or ""
                    extra = dict(state_json.get("extra") or {})
                    extra["input_source"] = input_source
                    extra["recovery_reason"] = "stale_ingest_requeue"
                    state_json["extra"] = extra
                    existing_run.state_json = state_json
                    existing_run.updated_at = datetime.now(timezone.utc)

                    await archive_publisher.enqueue_workflow_start(
                        run_id=existing_run.run_id,
                        batch_id=batch_id,
                        tenant_id=batch.tenant_id,
                        policy_snapshot_id=batch.policy_snapshot_id,
                        source_file_uris=source_file_uris,
                        page_count=page_count,
                        submitted_by=current.get("username") or "",
                        pages=pages,
                        extra={"input_source": input_source, "recovery_reason": "stale_ingest_requeue"},
                    )
                    await db.commit()
                    return {
                        "success": True,
                        "run_id": existing_run.run_id,
                        "batch_id": batch_id,
                        "status": "processing",
                        "message": "workflow_requeued",
                    }
                except Exception:
                    logger.exception("Failed to re-enqueue stale workflow run %s", existing_run.run_id)
                    raise HTTPException(status_code=503, detail="Failed to re-enqueue stale workflow run.")

        return {
            "success": True,
            "run_id": existing_run.run_id,
            "batch_id": batch_id,
            "status": "processing" if existing_run.run_status == "running" else "done",
            "message": "workflow_already_exists",
        }

    pages, source_file_uris, page_count, input_source = await _resolve_batch_start_inputs(
        db,
        batch_id=batch_id,
        tenant_id=batch.tenant_id,
    )
    if not pages and not source_file_uris:
        raise HTTPException(status_code=400, detail="Batch has no source files or completed OCR task results to start workflow.")
    if not pages:
        raise HTTPException(status_code=400, detail="Batch inputs are not page-ready yet. Complete OCR first or upload image files before starting workflow.")

    policy_snapshot_id = body.policy_snapshot_id if body else None
    if policy_snapshot_id:
        batch.policy_snapshot_id = policy_snapshot_id
    batch.status = "processing"
    batch.draft_status = "running"
    batch.page_count = max(int(batch.page_count or 0), int(page_count or 0), len(pages))

    run_id = f"wf_{batch_id}_{uuid4().hex[:8]}"
    workflow = WorkflowRun(
        run_id=run_id,
        batch_id=batch_id,
        tenant_id=batch.tenant_id,
        run_type="normal",
        run_status="running",
        current_stage="ingest_batch",
        policy_snapshot_id=batch.policy_snapshot_id,
        state_json={
            "request_id": str(uuid4()),
            "submitted_by": current.get("username") or "",
            "extra": {"input_source": input_source},
        },
    )
    db.add(workflow)
    await db.commit()

    queued = True
    try:
        await archive_publisher.enqueue_workflow_start(
            run_id=run_id,
            batch_id=batch_id,
            tenant_id=batch.tenant_id,
            policy_snapshot_id=batch.policy_snapshot_id,
            source_file_uris=source_file_uris,
            page_count=page_count,
            submitted_by=current.get("username") or "",
            pages=pages,
            extra={"input_source": input_source},
        )
    except Exception:
        queued = False

    return {
        "success": True,
        "run_id": run_id,
        "batch_id": batch_id,
        "status": "processing",
        "queued": queued,
    }


@router.get("/tasks")
async def list_review_tasks(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=500),
    task_type: str | None = Query(None, alias="type"),
    status_filter: str | None = Query(None, alias="status"),
    keyword: str | None = Query(None, alias="q"),
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    normalized_type = _normalize_review_type(task_type)
    stmt = select(ReviewTask).order_by(desc(ReviewTask.created_at))
    if not _is_platform_admin(current):
        stmt = stmt.where(ReviewTask.tenant_id == _tenant_id(current))
    tasks = (await db.execute(stmt)).scalars().all()

    allowed_statuses = _normalize_review_filter(status_filter)
    items = []

    # Resolve assignees; fallback chain: assignee -> batch operator -> batch creator
    user_ids = {task.assignee_user_id for task in tasks if task.assignee_user_id}
    batch_ids = {task.batch_id for task in tasks if task.batch_id}
    batch_operator_map: dict[str, int] = {}
    if batch_ids:
        assignment_rows = (
            await db.execute(
                select(BatchAssignment.batch_id, BatchAssignment.operator_id)
                .where(BatchAssignment.batch_id.in_(sorted(batch_ids)))
                .order_by(BatchAssignment.id)
            )
        ).all()
        for row in assignment_rows:
            bid = str(row[0] or "").strip()
            if bid and bid not in batch_operator_map:
                batch_operator_map[bid] = int(row[1])
                user_ids.add(int(row[1]))

        # Fallback to batch creator for batches without assignments
        unresolved_batch_ids = batch_ids - set(batch_operator_map.keys())
        if unresolved_batch_ids:
            creator_rows = (
                await db.execute(
                    select(BatchRecord.batch_id, BatchRecord.import_user_id)
                    .where(BatchRecord.batch_id.in_(sorted(unresolved_batch_ids)))
                    .where(BatchRecord.import_user_id.isnot(None))
                )
            ).all()
            for row in creator_rows:
                bid = str(row[0] or "").strip()
                if bid and row[1]:
                    batch_operator_map[bid] = int(row[1])
                    user_ids.add(int(row[1]))

    # Load batch creators for created_by_name
    batch_creator_map: dict[str, int] = {}
    if batch_ids:
        creator_rows = (await db.execute(
            select(BatchRecord.batch_id, BatchRecord.import_user_id)
            .where(BatchRecord.batch_id.in_(sorted(batch_ids)))
            .where(BatchRecord.import_user_id.isnot(None))
        )).all()
        for row in creator_rows:
            bid = str(row[0] or "").strip()
            if bid and row[1]:
                batch_creator_map[bid] = int(row[1])
                user_ids.add(int(row[1]))

    users = await _users_by_id(db, list(user_ids))
    for task in tasks:
        if normalized_type and task.task_type != normalized_type:
            continue
        if allowed_statuses and str(task.status or "").lower() not in allowed_statuses:
            continue
        if keyword and not _matches_keyword([task.review_task_id, task.batch_id, task.reason, *(task.affected_doc_ids_json or [])], keyword):
            continue
        effective_assignee_id = task.assignee_user_id or batch_operator_map.get(task.batch_id)
        creator_id = batch_creator_map.get(task.batch_id)
        items.append(_review_task_item(task, users, effective_assignee_id=effective_assignee_id, creator=users.get(creator_id) if creator_id else None))

    return _paginate(items, page, page_size)


@router.get("/tasks/my-assigned")
async def list_my_assigned_review_tasks(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=500),
    task_type: str | None = Query(None, alias="type"),
    status_filter: str | None = Query(None, alias="status"),
    keyword: str | None = Query(None, alias="q"),
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user_id = int(current.get("user_id") or 0)
    tenant_id = _tenant_id(current)
    if not user_id:
        return _paginate([], page, page_size)

    # 1. 通过 BatchAssignment 分配的批次
    assigned_batch_rows = (
        await db.execute(
            select(BatchAssignment.batch_id).where(
                BatchAssignment.operator_id == user_id,
                BatchAssignment.tenant_id == tenant_id,
            )
        )
    ).all()
    my_batch_ids = {str(row[0] or "").strip() for row in assigned_batch_rows if str(row[0] or "").strip()}

    # 2. 用户自己创建的批次（创建人应能看到自己批次的审核任务）
    created_batch_rows = (
        await db.execute(
            select(BatchRecord.batch_id).where(
                BatchRecord.import_user_id == user_id,
                BatchRecord.tenant_id == tenant_id,
            )
        )
    ).all()
    my_batch_ids |= {str(row[0] or "").strip() for row in created_batch_rows if str(row[0] or "").strip()}

    normalized_type = _normalize_review_type(task_type)
    allowed_statuses = _normalize_review_filter(status_filter)
    if my_batch_ids:
        stmt = (
            select(ReviewTask)
            .where(ReviewTask.tenant_id == tenant_id)
            .where(
                (ReviewTask.batch_id.in_(sorted(my_batch_ids)))
                | (ReviewTask.assignee_user_id == user_id)
            )
            .order_by(desc(ReviewTask.created_at))
        )
    else:
        stmt = (
            select(ReviewTask)
            .where(ReviewTask.tenant_id == tenant_id)
            .where(ReviewTask.assignee_user_id == user_id)
            .order_by(desc(ReviewTask.created_at))
        )
    tasks = (await db.execute(stmt)).scalars().all()

    user_ids = {task.assignee_user_id for task in tasks if task.assignee_user_id}
    batch_ids = {task.batch_id for task in tasks if task.batch_id}
    batch_operator_map: dict[str, int] = {}
    if batch_ids:
        assignment_rows = (
            await db.execute(
                select(BatchAssignment.batch_id, BatchAssignment.operator_id)
                .where(BatchAssignment.batch_id.in_(sorted(batch_ids)))
                .order_by(BatchAssignment.id)
            )
        ).all()
        for row in assignment_rows:
            bid = str(row[0] or "").strip()
            if bid and bid not in batch_operator_map:
                batch_operator_map[bid] = int(row[1])
                user_ids.add(int(row[1]))

        unresolved_batch_ids = batch_ids - set(batch_operator_map.keys())
        if unresolved_batch_ids:
            creator_rows = (
                await db.execute(
                    select(BatchRecord.batch_id, BatchRecord.import_user_id)
                    .where(BatchRecord.batch_id.in_(sorted(unresolved_batch_ids)))
                    .where(BatchRecord.import_user_id.isnot(None))
                )
            ).all()
            for row in creator_rows:
                bid = str(row[0] or "").strip()
                if bid and row[1]:
                    batch_operator_map[bid] = int(row[1])
                    user_ids.add(int(row[1]))

    # Load batch creators for created_by_name
    batch_creator_map: dict[str, int] = {}
    if batch_ids:
        bc_rows = (await db.execute(
            select(BatchRecord.batch_id, BatchRecord.import_user_id)
            .where(BatchRecord.batch_id.in_(sorted(batch_ids)))
            .where(BatchRecord.import_user_id.isnot(None))
        )).all()
        for row in bc_rows:
            bid = str(row[0] or "").strip()
            if bid and row[1]:
                batch_creator_map[bid] = int(row[1])
                user_ids.add(int(row[1]))

    users = await _users_by_id(db, list(user_ids))
    items = []
    for task in tasks:
        if normalized_type and task.task_type != normalized_type:
            continue
        if allowed_statuses and str(task.status or "").lower() not in allowed_statuses:
            continue
        if keyword and not _matches_keyword([task.review_task_id, task.batch_id, task.reason, *(task.affected_doc_ids_json or [])], keyword):
            continue
        effective_assignee_id = task.assignee_user_id or batch_operator_map.get(task.batch_id)
        creator_id = batch_creator_map.get(task.batch_id)
        items.append(_review_task_item(task, users, effective_assignee_id=effective_assignee_id, creator=users.get(creator_id) if creator_id else None))

    return _paginate(items, page, page_size)


@router.post("/tasks/assign")
async def assign_review_tasks(
    body: ReviewTaskAssignRequest,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    if not (_is_platform_admin(current) or _is_tenant_admin(current)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="只有管理员可以分配审核任务。")

    task_ids = [str(task_id or "").strip() for task_id in (body.task_ids or []) if str(task_id or "").strip()]
    if not task_ids:
        raise HTTPException(status_code=400, detail="task_ids 不能为空。")

    assignee: AppUser | None = None
    if body.assignee_user_id:
        assignee = (
            await db.execute(
                select(AppUser).where(AppUser.id == body.assignee_user_id).limit(1)
            )
        ).scalar_one_or_none()
    elif body.assignee_username:
        assignee = (
            await db.execute(
                select(AppUser).where(AppUser.username == str(body.assignee_username).strip()).limit(1)
            )
        ).scalar_one_or_none()

    if not assignee:
        raise HTTPException(status_code=404, detail="目标执行人不存在。")
    if not _is_platform_admin(current) and assignee.tenant_id != _tenant_id(current):
        raise HTTPException(status_code=404, detail="目标执行人不存在。")
    if assignee.status != "active":
        raise HTTPException(status_code=400, detail="目标执行人未激活。")

    effective_tenant_id = assignee.tenant_id if assignee.tenant_id else _tenant_id(current)
    tasks = (
        await db.execute(
            select(ReviewTask).where(
                ReviewTask.review_task_id.in_(task_ids),
                ReviewTask.tenant_id == effective_tenant_id,
            )
        )
    ).scalars().all()
    if not tasks:
        raise HTTPException(status_code=404, detail="审核任务不存在。")

    affected = 0
    for task in tasks:
        task.assignee_user_id = assignee.id
        affected += 1
        db.add(
            ReviewActionLog(
                review_task_id=task.review_task_id,
                batch_id=task.batch_id,
                operator_user_id=int(current.get("user_id") or 0),
                action="assign",
                before_snapshot_json={"assignee_user_id": None},
                after_snapshot_json={"assignee_user_id": assignee.id},
                note=body.notes,
            )
        )

    # 创建通知给被分配的执行人
    task_count = len(tasks)
    task_type_label = {
        "boundary": "边界审核",
        "metadata": "著录审核",
        "ordering": "排序审核",
        "final_release": "发布确认",
    }
    type_names = list({task_type_label.get(t.task_type, t.task_type) for t in tasks})
    type_str = "、".join(type_names[:3])
    await _create_notification(
        db,
        user_id=assignee.id,
        tenant_id=effective_tenant_id,
        type="task_assigned",
        title=f"您有 {task_count} 个新任务被分配",
        content=f"管理员已将 {task_count} 个{type_str}任务分配给您。",
        link="/tasks",
    )

    await db.commit()
    return {
        "affected": affected,
        "assignee_user_id": assignee.id,
        "assignee_username": assignee.username,
    }


@router.get("/tasks/{task_id}")
async def get_review_task(
    task_id: str,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    task = await _find_review_task(db, task_id, current)
    if not task:
        raise HTTPException(status_code=404, detail="Review task not found.")
    # 边界审核需要展示该批次全部文档以便审核员判断分件边界
    doc_id_filter = None if task.task_type in ("boundary", "boundary_review") else list(task.affected_doc_ids_json or []) or None
    docs = await _serialize_doc_versions(db, task.batch_id, doc_id_filter)
    primary_doc_pages = list(docs[0].get("ocr_pages") or []) if docs else []
    return {
        **_review_task_item(task, await _users_by_id(db, [task.assignee_user_id or 0])),
        "docs": docs,
        "doc_units": docs,
        "ocr_pages": primary_doc_pages,
        "pages": primary_doc_pages,
        "batch_id": task.batch_id,
        "reason": task.reason,
        "evidence": task.evidence_json or {},
        "confidence": task.confidence,
        "review_result": task.result_json or {},
    }


@router.get("/tasks/{task_id}/workflow-events")
async def get_review_task_workflow_events(
    task_id: str,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    task = await _find_review_task(db, task_id, current)
    if not task:
        raise HTTPException(status_code=404, detail="Review task not found.")
    logs = (
        await db.execute(
            select(ReviewActionLog)
            .where(ReviewActionLog.review_task_id == task.review_task_id)
            .order_by(desc(ReviewActionLog.occurred_at))
        )
    ).scalars().all()
    users = await _users_by_id(db, [log.operator_user_id or 0 for log in logs])
    items = [
        {
            "id": log.id,
            "action": log.action,
            "operator": (users.get(log.operator_user_id or 0).display_name or users.get(log.operator_user_id or 0).username)
            if users.get(log.operator_user_id or 0)
            else None,
            "note": log.note,
            "before": log.before_snapshot_json or {},
            "after": log.after_snapshot_json or {},
            "occurred_at": log.occurred_at.isoformat() if log.occurred_at else None,
        }
        for log in logs
    ]
    return {"items": items, "total": len(items)}


@router.post("/tasks/{task_id}/submit")
async def submit_review(
    task_id: str,
    body: ReviewSubmitRequest,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    task = await _find_review_task(db, task_id, current)
    if not task:
        raise HTTPException(status_code=404, detail="Review task not found.")

    review_result = _build_review_result(task, body)
    await submit_review_result(
        db,
        review_task_id=task.review_task_id,
        user_id=int(current.get("user_id") or 0),
        result=review_result,
        note=body.reason or (body.metadata or {}).get("notes", ""),
    )

    rework: ReworkTask | None = None
    is_reject = str(body.decision or "approve").strip().lower() == "reject"
    if is_reject:
        # 驳回：将审核任务标记为 rejected（区别于正常提交的 submitted）
        # submit_review_result 已将 status 设为 submitted 并 commit，这里覆写为 rejected
        review_task_obj = (
            await db.execute(
                select(ReviewTask).where(ReviewTask.review_task_id == task.review_task_id).limit(1)
            )
        ).scalar_one_or_none()
        if review_task_obj:
            review_task_obj.status = "rejected"

        rework_payload = dict(body.rework or {})
        rework = await _create_rework_task(
            db,
            current=current,
            batch_id=task.batch_id,
            record_id=str(rework_payload.get("record_id") or body.doc_id or "") or None,
            record_version=rework_payload.get("record_version") or 1,
            issue_type=rework_payload.get("issue_type") or task.task_type,
            description=rework_payload.get("description") or body.reason or task.reason or "人工驳回",
            priority=rework_payload.get("priority") or "normal",
            rework_level=rework_payload.get("rework_level") or "partial",
            affected_scope={
                "doc_ids": list(task.affected_doc_ids_json or []),
                "page_ids": list(task.affected_page_ids_json or []),
                "source_review_task_id": task.review_task_id,
                "source_review_type": task.task_type,
            },
        )
        return {
            "id": task.review_task_id,
            "submitted": True,
            "rework_id": rework.rework_task_id,
        }

    resumed = False
    if task.run_id:
        try:
            resumed = await _enqueue_review_resume_if_ready(
                db,
                task=task,
                review_result=review_result,
            )
        except Exception:
            resumed = False
    return {
        "id": task.review_task_id,
        "submitted": True,
        "resumed": resumed,
    }


@router.get("/batches/{batch_id}/docs")
async def list_doc_units(
    batch_id: str,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    batch = await _find_batch(db, batch_id, current)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")
    items = await _serialize_doc_versions(db, batch_id)
    return {"items": items, "total": len(items)}


@router.get("/batches/{batch_id}/docs/{doc_id}")
async def get_doc_unit(
    batch_id: str,
    doc_id: str,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    batch = await _find_batch(db, batch_id, current)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")
    items = await _serialize_doc_versions(db, batch_id, [doc_id])
    if not items:
        raise HTTPException(status_code=404, detail="Document unit not found.")
    return items[0]


@router.patch("/batches/{batch_id}/docs/{doc_id}/metadata")
async def update_doc_metadata(
    batch_id: str,
    doc_id: str,
    body: DocMetadataUpdateRequest,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    batch = await _find_batch(db, batch_id, current)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")

    version = (
        await db.execute(
            select(DocVersion).where(DocVersion.batch_id == batch_id, DocVersion.doc_id == doc_id, DocVersion.is_current.is_(True)).limit(1)
        )
    ).scalar_one_or_none()
    if not version:
        raise HTTPException(status_code=404, detail="Document version not found.")

    metadata = dict(version.metadata_json or {})
    payload = body.model_dump(exclude_none=True)
    if "responsible" in payload and "responsible_party" not in payload:
        payload["responsible_party"] = payload["responsible"]
    metadata.update(payload)
    version.metadata_json = metadata
    await db.commit()
    return {
        "id": doc_id,
        "metadata": metadata,
        "fields": metadata,
    }


# ── Archive naming (档号命名) ─────────────────────────────────────────────────


@router.get("/batches/{batch_id}/archive-naming/suggest")
async def suggest_archive_naming(
    batch_id: str,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """分析批次文档，判断是否已含档号命名，返回命名建议。

    返回结构：
    - has_archive_no: bool — 是否已有档号
    - parsed: { fonds_code, year, retention_code, item_no } — 解析出的档号组成
    - docs: [{ doc_id, archive_no, storage_path, needs_naming }] — 各文档状态
    """
    from app.domains.archive.archive_no_utils import (
        extract_archive_no_from_filename,
        archive_no_to_storage_path,
    )

    batch = await _find_batch(db, batch_id, current)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")

    versions = await _current_doc_versions_by_batch(db, batch_id)
    selected = sorted(versions.values(), key=lambda v: (v.sort_index, v.created_at or _utc_now()))

    # 获取源文件名 → 用于解析档号
    source_files = (
        await db.execute(
            select(SourceFile)
            .where(SourceFile.batch_id == batch_id)
            .order_by(SourceFile.created_at)
        )
    ).scalars().all()

    page_id_pool = [pid for v in selected for pid in (v.page_ids_json or [])]
    page_map = await _page_records_by_ids(db, page_id_pool)

    _page_offset = 0
    _page_idx_to_source_name: dict[int, str] = {}
    for sf in source_files:
        for pi in range(_page_offset, _page_offset + (sf.page_count or 0)):
            _page_idx_to_source_name[pi] = sf.original_filename or ""
        _page_offset += sf.page_count or 0

    docs_info: list[dict[str, Any]] = []
    parsed_example: dict[str, str] = {}
    all_have_archive = True
    # Collect OCR text snippets per doc for AI suggestion
    docs_needing_ai: list[tuple[int, str]] = []  # (index_in_docs_info, ocr_snippet)

    for version in selected:
        metadata = dict(version.metadata_json or {})
        page_ids = list(version.page_ids_json or [])
        page_records = [page_map[pid] for pid in page_ids if pid in page_map]

        # 尝试从 metadata 获取档号
        arch_no = metadata.get("archive_no", "")
        if not _is_valid_archive_no(arch_no):
            arch_no = ""

        # 尝试从源文件名解析档号
        if not arch_no and page_records:
            first_idx = page_records[0].page_index
            source_name = _page_idx_to_source_name.get(first_idx, "")
            arch_no = extract_archive_no_from_filename(source_name)

        storage = archive_no_to_storage_path(arch_no) if arch_no else ""
        needs_naming = not bool(arch_no)
        if needs_naming:
            all_have_archive = False

        # 解析档号组成部分
        if arch_no and not parsed_example:
            parsed_example = _parse_archive_no_components(arch_no)

        doc_entry: dict[str, Any] = {
            "doc_id": version.doc_id,
            "sort_index": version.sort_index,
            "title": metadata.get("title", ""),
            "archive_no": arch_no,
            "storage_path": storage,
            "needs_naming": needs_naming,
            "page_count": len(page_ids),
            "ai_suggestion": None,
        }
        docs_info.append(doc_entry)

        # Gather OCR text for AI analysis (first ~800 chars from first 2 pages)
        if needs_naming and page_records:
            snippets: list[str] = []
            for pr in page_records[:2]:
                txt = getattr(pr, "ocr_text", "") or ""
                if txt:
                    snippets.append(txt[:400])
            if snippets:
                docs_needing_ai.append((len(docs_info) - 1, "\n".join(snippets)))

    # ── AI suggestion for unnamed docs ──────────────────────────────
    if docs_needing_ai:
        try:
            ai_suggestions = await _ai_suggest_archive_naming(docs_needing_ai, docs_info)
            for idx, suggestion in ai_suggestions.items():
                docs_info[idx]["ai_suggestion"] = suggestion
        except Exception as exc:
            logger.warning("[%s] AI archive naming suggestion failed: %s", batch_id, exc)

    return {
        "has_archive_no": all_have_archive,
        "parsed": parsed_example,
        "docs": docs_info,
        "total": len(docs_info),
    }


async def _ai_suggest_archive_naming(
    docs_needing_ai: list[tuple[int, str]],
    docs_info: list[dict[str, Any]],
) -> dict[int, dict[str, str]]:
    """调用 LLM 为未命名文档推荐全宗代码、年度、保管期限。

    返回 {index_in_docs_info: {"fonds_code": ..., "year": ..., "retention_code": ...}}
    """
    import json as _json

    from app.llm.client import get_llm_client
    from app.llm.base import LLMMessage

    llm = get_llm_client()
    if not llm.is_available():
        return {}

    # Build concise prompt with all docs at once (batch call)
    doc_descriptions: list[str] = []
    idx_map: list[int] = []  # position → docs_info index
    for doc_idx, ocr_text in docs_needing_ai[:20]:  # cap at 20 docs
        title = docs_info[doc_idx].get("title", "") or "未命名"
        doc_descriptions.append(f"文档{len(doc_descriptions)+1}: 标题=\"{title}\"\n内容摘要: {ocr_text[:300]}")
        idx_map.append(doc_idx)

    prompt = (
        "你是档案管理专家。根据以下文档的 OCR 识别内容，为每个文档推荐最合适的归档分类。\n\n"
        "可选全宗代码:\n"
        "- WS: 文书档案（行政公文、通知、会议纪要、工作报告等）\n"
        "- KJ: 科技档案（科研项目、技术报告、专利等）\n"
        "- RS: 人事档案（人员任免、考核、招聘等）\n"
        "- CW: 财务档案（财务报表、预算、审计等）\n"
        "- JJ: 基建档案（工程、建设、施工等）\n"
        "- SB: 设备档案（设备采购、维修、台账等）\n"
        "- HB: 会标档案（会议标准文件等）\n"
        "- ZP: 照片档案\n\n"
        "可选保管期限: D10(永久), D30(30年), D10Y(10年)\n\n"
        "请根据文档内容判断年度（从文中日期提取，格式YYYY），全宗代码和保管期限。\n\n"
        + "\n\n".join(doc_descriptions)
        + "\n\n请严格以 JSON 数组格式返回，每个元素: "
        '{"doc_index": 1, "fonds_code": "WS", "year": "2024", "retention_code": "D30", "reason": "简短理由"}\n'
        "只返回 JSON 数组，不要其他文字。"
    )

    try:
        resp = await llm.chat_completion(
            [
                LLMMessage(role="system", content="你是专业的档案分类专家，输出纯JSON。"),
                LLMMessage(role="user", content=prompt),
            ],
            temperature=0.1,
            response_format={"type": "json_object"},
            timeout_seconds=30,
        )
        raw = resp.content.strip()
        # Parse JSON — may be wrapped in {"suggestions": [...]} or bare [...]
        parsed = _json.loads(raw)
        if isinstance(parsed, dict):
            # Find the first list value in known keys, falling back to any list value
            for k in ("suggestions", "docs", "results", "data"):
                if isinstance(parsed.get(k), list):
                    parsed = parsed[k]
                    break
            else:
                # Last resort: pick first list value from any key
                parsed = next((v for v in parsed.values() if isinstance(v, list)), [])
        if not isinstance(parsed, list):
            return {}

        result: dict[int, dict[str, str]] = {}
        for item in parsed:
            if not isinstance(item, dict):
                continue
            di = item.get("doc_index")
            if di is None:
                continue
            list_pos = int(di) - 1  # 1-based → 0-based
            if 0 <= list_pos < len(idx_map):
                real_idx = idx_map[list_pos]
                result[real_idx] = {
                    "fonds_code": str(item.get("fonds_code", "")).upper().strip(),
                    "year": str(item.get("year", "")).strip(),
                    "retention_code": str(item.get("retention_code", "")).upper().strip(),
                    "reason": str(item.get("reason", "")).strip(),
                }
        return result
    except Exception as exc:
        logger.warning("AI archive naming LLM call failed: %s", exc)
        return {}


def _parse_archive_no_components(archive_no: str) -> dict[str, str]:
    """将档号拆解为组成部分：全宗代码、年度、保管期限、件号。"""
    if not archive_no:
        return {}
    normalized = (
        archive_no.strip()
        .replace("·", ".")
        .replace("\uff1f", ".")
        .replace("?", ".")
    )
    # WS·2024·D30-0156 or WS.2024.D10-0001
    m = re.match(r"^([A-Za-z]{2,6})[.]?(\d{4})[.]?([A-Za-z]\d+[A-Za-z]?)[-.]?(\d+)$", normalized)
    if m:
        return {
            "fonds_code": m.group(1).upper(),
            "year": m.group(2),
            "retention_code": m.group(3).upper(),
            "item_no": m.group(4),
        }
    # KJ-A-2023-B1-0005
    parts = re.split(r"[-.]", normalized)
    if len(parts) >= 5:
        return {
            "fonds_code": parts[0].upper(),
            "year": next((p for p in parts[1:] if re.fullmatch(r"\d{4}", p)), ""),
            "retention_code": next((p for p in parts[1:] if re.match(r"[A-Za-z]", p) and not re.fullmatch(r"[A-Za-z]{2,6}", p)), ""),
            "item_no": parts[-1] if parts[-1].isdigit() else "",
        }
    return {}


@router.get("/batches/{batch_id}/archive-naming/next-item-no")
async def get_next_item_no(
    batch_id: str,
    fonds_code: str,
    year: str,
    retention_code: str,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """查询指定全宗/年度/期限下的最大件号，返回下一个可用件号。"""
    batch = await _find_batch(db, batch_id, current)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")

    prefix = f"{fonds_code.upper()}·{year}·{retention_code.upper()}-"
    prefix_alt = f"{fonds_code.upper()}.{year}.{retention_code.upper()}-"

    # 查找同租户下所有文档版本的 metadata_json->archive_no 中匹配前缀的最大件号
    all_versions = (
        await db.execute(
            select(DocVersion).where(
                DocVersion.batch_id.in_(
                    select(BatchRecord.batch_id).where(BatchRecord.tenant_id == batch.tenant_id)
                ),
                DocVersion.is_current.is_(True),
            )
        )
    ).scalars().all()

    max_no = 0
    for v in all_versions:
        arch = (v.metadata_json or {}).get("archive_no", "")
        if not arch:
            continue
        normalized = arch.replace("·", ".").replace("?", ".")
        for pfx in (prefix.replace("·", "."), prefix_alt):
            if normalized.upper().startswith(pfx.upper()):
                tail = normalized[len(pfx):]
                num_match = re.match(r"^(\d+)", tail)
                if num_match:
                    max_no = max(max_no, int(num_match.group(1)))
                break

    return {
        "fonds_code": fonds_code.upper(),
        "year": year,
        "retention_code": retention_code.upper(),
        "max_item_no": max_no,
        "next_item_no": max_no + 1,
    }


@router.post("/batches/{batch_id}/archive-naming/apply")
async def apply_archive_naming(
    batch_id: str,
    body: ArchiveNamingRequest,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """为文档分配档号和存放路径。

    每个文档可独立设置全宗代码/年度/保管期限，件号按相同组合自动递增。
    """
    from app.domains.archive.archive_no_utils import archive_no_to_storage_path

    batch = await _find_batch(db, batch_id, current)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")

    # Validate each doc config
    for cfg in body.docs:
        fonds = cfg.fonds_code.upper().strip()
        year = cfg.year.strip()
        retention = cfg.retention_code.upper().strip()
        if not re.fullmatch(r"[A-Za-z]{1,10}", fonds):
            raise HTTPException(status_code=400, detail=f"文档 {cfg.doc_id} 全宗代码格式不正确: {fonds}")
        if not re.fullmatch(r"\d{4}", year):
            raise HTTPException(status_code=400, detail=f"文档 {cfg.doc_id} 年度应为4位数字: {year}")
        if not re.fullmatch(r"[A-Za-z]\d+[A-Za-z]?", retention):
            raise HTTPException(status_code=400, detail=f"文档 {cfg.doc_id} 保管期限代码格式不正确: {retention}")

    # Build lookup: doc_id → config
    config_by_doc: dict[str, ArchiveNamingDocConfig] = {cfg.doc_id: cfg for cfg in body.docs}

    versions = await _current_doc_versions_by_batch(db, batch_id)

    # Pre-fetch next item numbers per unique (fonds, year, retention) group
    groups: dict[str, int] = {}  # "FONDS|YEAR|RET" → next_item_no
    for cfg in body.docs:
        key = f"{cfg.fonds_code.upper()}|{cfg.year}|{cfg.retention_code.upper()}"
        if key not in groups:
            info = await get_next_item_no(
                batch_id, cfg.fonds_code, cfg.year, cfg.retention_code, current, db
            )
            groups[key] = info["next_item_no"]

    results: list[dict[str, Any]] = []
    for version in sorted(versions.values(), key=lambda v: (v.sort_index, v.created_at or _utc_now())):
        metadata = dict(version.metadata_json or {})
        existing_arch = metadata.get("archive_no", "")

        # Already has a valid archive number → skip
        if _is_valid_archive_no(existing_arch):
            results.append({
                "doc_id": version.doc_id,
                "archive_no": existing_arch,
                "storage_path": archive_no_to_storage_path(existing_arch),
                "skipped": True,
            })
            continue

        cfg = config_by_doc.get(version.doc_id)
        if not cfg:
            # No config provided for this doc → skip
            results.append({
                "doc_id": version.doc_id,
                "archive_no": "",
                "storage_path": "",
                "skipped": True,
            })
            continue

        fonds = cfg.fonds_code.upper().strip()
        year = cfg.year.strip()
        retention = cfg.retention_code.upper().strip()
        key = f"{fonds}|{year}|{retention}"
        item_no = groups[key]

        archive_no = f"{fonds}·{year}·{retention}-{str(item_no).zfill(4)}"
        storage_path = archive_no_to_storage_path(archive_no)

        metadata["archive_no"] = archive_no
        metadata["storage_path"] = storage_path
        version.metadata_json = metadata

        results.append({
            "doc_id": version.doc_id,
            "archive_no": archive_no,
            "storage_path": storage_path,
            "skipped": False,
        })
        groups[key] = item_no + 1

    await db.commit()

    return {
        "applied": len([r for r in results if not r["skipped"]]),
        "skipped": len([r for r in results if r["skipped"]]),
        "docs": results,
    }


# ── Policy snapshot CRUD ─────────────────────────────────────────────────────


@router.post("/policy-snapshots", status_code=status.HTTP_201_CREATED)
async def create_policy_snapshot(
    body: PolicySnapshotCreateRequest,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    if not _is_platform_admin(current):
        raise HTTPException(status_code=403, detail="Only admins can create policy snapshots.")
    tenant_id = _tenant_id(current)
    snapshot_id = f"ps_{tenant_id}_{uuid4().hex[:8]}"
    version_tag = (body.version_tag or "").strip() or f"v{_utc_now().strftime('%Y%m%d%H%M%S')}"
    snapshot = PolicySnapshot(
        snapshot_id=snapshot_id,
        tenant_id=tenant_id,
        version_tag=version_tag,
        rules_json=body.rules_json or {},
        created_by=current.get("username") or str(current.get("user_id", "")),
    )
    db.add(snapshot)
    await db.commit()
    await db.refresh(snapshot)
    return {
        "id": snapshot.snapshot_id,
        "snapshot_id": snapshot.snapshot_id,
        "version": snapshot.version_tag,
        "created_by": snapshot.created_by,
        "created_at": snapshot.created_at.isoformat() if snapshot.created_at else None,
        "rules_json": snapshot.rules_json or {},
    }


@router.put("/policy-snapshots/{snapshot_id}")
async def update_policy_snapshot(
    snapshot_id: str,
    body: PolicySnapshotUpdateRequest,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    if not _is_platform_admin(current):
        raise HTTPException(status_code=403, detail="Only admins can update policy snapshots.")
    snapshot = await _find_policy_snapshot(db, snapshot_id, current)
    if not snapshot:
        raise HTTPException(status_code=404, detail="Policy snapshot not found.")
    if body.version_tag is not None:
        snapshot.version_tag = body.version_tag.strip() or snapshot.version_tag
    if body.rules_json is not None:
        snapshot.rules_json = body.rules_json
    await db.commit()
    await db.refresh(snapshot)
    return {
        "id": snapshot.snapshot_id,
        "snapshot_id": snapshot.snapshot_id,
        "version": snapshot.version_tag,
        "created_by": snapshot.created_by,
        "created_at": snapshot.created_at.isoformat() if snapshot.created_at else None,
        "rules_json": snapshot.rules_json or {},
    }


# ── Batch file management ────────────────────────────────────────────────────


@router.get("/batches/{batch_id}/files")
async def list_batch_files(
    batch_id: str,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    batch = await _find_batch(db, batch_id, current)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")
    files = (
        await db.execute(
            select(SourceFile)
            .where(SourceFile.batch_id == batch_id)
            .order_by(SourceFile.created_at)
        )
    ).scalars().all()
    items = [
        {
            "id": f.file_id,
            "file_id": f.file_id,
            "name": f.original_filename,
            "file_name": f.original_filename,
            "original_filename": f.original_filename,
            "size": f.file_size_bytes,
            "file_size": f.file_size_bytes,
            "file_size_bytes": f.file_size_bytes,
            "mime_type": f.mime_type,
            "content_type": f.mime_type,
            "page_count": f.page_count,
            "process_status": f.process_status,
            "archive_path": _parse_archive_path(f.original_filename),
            "created_at": f.created_at.isoformat() if f.created_at else None,
        }
        for f in files
    ]
    return {"items": items, "total": len(items)}


@router.post("/batches/{batch_id}/files", status_code=status.HTTP_201_CREATED)
async def upload_batch_files(
    batch_id: str,
    files: list[UploadFile] = File(...),
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    batch = await _find_batch(db, batch_id, current)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")
    if batch.status not in {"pending", "draft", "created"}:
        raise HTTPException(status_code=400, detail="Batch is not in an uploadable state.")

    from app.config import ALLOWED_EXTENSIONS, UPLOAD_DIR

    uploaded = []
    for upload_file in files:
        filename = upload_file.filename or "unknown"
        ext = Path(filename).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"File type '{ext}' is not allowed. Accepted: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
            )
        content = await upload_file.read()
        file_hash = hashlib.sha256(content).hexdigest()
        file_id = f"sf_{batch_id}_{uuid4().hex[:8]}"

        # Parse filename for 5-level archive directory:
        #   根目录/类别(全宗)/年度/保管期限/件号
        # Patterns:  "WS · 2024 · D30-0156-001.jpg" or "KJ-JJ-2017-02-001-000.jpg"
        archive_path = _parse_archive_path(filename)
        if archive_path:
            save_dir = UPLOAD_DIR / "archive" / archive_path
        else:
            save_dir = UPLOAD_DIR / "batches" / batch_id
        save_dir.mkdir(parents=True, exist_ok=True)
        save_path = save_dir / f"{file_id}{ext}"
        save_path.write_bytes(content)

        sf = SourceFile(
            file_id=file_id,
            batch_id=batch_id,
            tenant_id=_tenant_id(current),
            original_filename=filename,
            storage_uri=str(save_path),
            file_size_bytes=len(content),
            mime_type=upload_file.content_type or "application/octet-stream",
            file_hash=file_hash,
            uploaded_by=current.get("user_id"),
            process_status="pending",
        )
        db.add(sf)
        uploaded.append({
            "file_id": file_id,
            "original_filename": filename,
            "file_size_bytes": len(content),
            "archive_path": archive_path or "",
        })
    await db.commit()
    return {"uploaded": uploaded, "count": len(uploaded)}


_MIDDLE_DOT_RE = re.compile(r"[\s]*[·\u00b7\u2022\u30fb\u00b0\.\uff0e][\s]*")


def _parse_archive_path(filename: str) -> str:
    """Parse filename to extract 5-level archive directory structure.

    Supported patterns:
      - "WS · 2024 · D30-0156-001.jpg"  →  WS/2024/D30/0156
      - "WS·2024·D30-0156-001.jpg"      →  WS/2024/D30/0156
      - "KJ-JJ-2017-02-001-000.jpg"     →  KJ-JJ/2017/02/001
      - General: CATEGORY[-SUB]-YEAR-PERIOD-ITEM[-PAGE].ext

    Returns relative path string (e.g. "WS/2024/D30/0156") or empty string.
    """
    stem = Path(filename).stem.strip()

    # Normalize all middle-dot variants (·•・．etc.) to a single separator
    normalized = _MIDDLE_DOT_RE.sub("|", stem)

    # Pattern 1: middle-dot separated — "WS|2024|D30-0156-001"
    dot_parts = normalized.split("|")
    if len(dot_parts) >= 3:
        category = dot_parts[0].strip()
        year = dot_parts[1].strip()
        rest = dot_parts[2].strip()  # e.g. "D30-0156-001"
        if re.match(r"^\d{4}$", year) and category.isalpha():
            rest_parts = rest.split("-")
            if len(rest_parts) >= 2:
                period = rest_parts[0]
                item_no = rest_parts[1]
                if re.match(r"^[A-Za-z0-9]+$", period) and re.match(r"^\d+$", item_no):
                    return f"{category.upper()}/{year}/{period.upper()}/{item_no.zfill(4)}"

    # Pattern 2: "KJ-JJ-2017-02-001-000" (all-dash separated, 4+ segments)
    parts = stem.split("-")
    if len(parts) >= 5:
        year_idx = None
        for i, p in enumerate(parts):
            if re.match(r"^\d{4}$", p.strip()):
                year_idx = i
                break
        if year_idx is not None and year_idx >= 1:
            category = "-".join(p.strip() for p in parts[:year_idx]).upper()
            year = parts[year_idx].strip()
            period = parts[year_idx + 1].strip() if year_idx + 1 < len(parts) else "D10"
            item_no = parts[year_idx + 2].strip() if year_idx + 2 < len(parts) else "0001"
            if re.match(r"^[A-Za-z0-9]+$", period) and re.match(r"^\d+$", item_no):
                return f"{category}/{year}/{period.upper()}/{item_no.zfill(4)}"

    return ""


@router.delete("/batches/{batch_id}/files/{file_id}")
async def delete_batch_file(
    batch_id: str,
    file_id: str,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Delete a single file from a batch (only when batch is in draft/pending state)."""
    batch = await _find_batch(db, batch_id, current)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")
    if batch.status not in {"pending", "draft", "created"}:
        raise HTTPException(status_code=400, detail="批次状态不允许删除文件，仅草稿/待处理状态可操作。")

    # Check permission: sys_admin cannot delete; only batch owner or tenant_admin
    role = effective_role(current)
    if role == "sys_admin":
        raise HTTPException(status_code=403, detail="系统管理员不能删除批次文件。")

    result = await db.execute(
        select(SourceFile).where(
            SourceFile.file_id == file_id,
            SourceFile.batch_id == batch_id,
        )
    )
    sf = result.scalar_one_or_none()
    if not sf:
        raise HTTPException(status_code=404, detail="文件不存在。")

    # Delete physical file
    try:
        file_path = Path(sf.storage_uri)
        if file_path.exists():
            file_path.unlink()
    except Exception:
        pass  # best-effort deletion of physical file

    await db.delete(sf)
    await db.commit()
    return {"deleted": file_id, "filename": sf.original_filename}


@router.delete("/batches/{batch_id}")
async def delete_batch(
    batch_id: str,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Delete a batch and all associated data (cascade)."""
    batch = await _find_batch(db, batch_id, current)
    if not batch:
        raise HTTPException(status_code=404, detail="批次不存在。")

    role = effective_role(current)
    if role not in ("sys_admin", "tenant_admin"):
        # Operators can only delete their own draft batches
        if batch.status not in ("pending", "draft", "created"):
            raise HTTPException(status_code=403, detail="仅管理员可删除非草稿批次。")
        if batch.import_user_id != current.get("user_id"):
            raise HTTPException(status_code=403, detail="只能删除自己创建的批次。")

    # Cascade delete all related records
    cascade_tables = [
        (BatchAssignment, BatchAssignment.batch_id),
        (BatchBoundaryDecision, BatchBoundaryDecision.batch_id),
        (BatchBoundaryFeedback, BatchBoundaryFeedback.batch_id),
        (BatchBoundaryTruthTaskMap, BatchBoundaryTruthTaskMap.batch_id),
        (BatchDocumentGroup, BatchDocumentGroup.batch_id),
        (BatchPageSequence, BatchPageSequence.batch_id),
        (BatchQAFeedback, BatchQAFeedback.batch_id),
        (BatchQARecord, BatchQARecord.batch_id),
        (BatchTruthDocumentField, BatchTruthDocumentField.batch_id),
        (BatchTruthTaskMap, BatchTruthTaskMap.batch_id),
        (ReviewActionLog, ReviewActionLog.batch_id),
        (ReviewTask, ReviewTask.batch_id),
        (ReworkTask, ReworkTask.batch_id),
        (DocVersion, DocVersion.batch_id),
        (DocUnit, DocUnit.batch_id),
        (ArtifactFile, ArtifactFile.batch_id),
        (WorkflowCheckpoint, WorkflowCheckpoint.batch_id),
        (WorkflowRun, WorkflowRun.batch_id),
        (ArchiveRecord, ArchiveRecord.batch_id),
        (OCRTask, OCRTask.batch_id),
        (PageRecord, PageRecord.batch_id),
        (SourceFile, SourceFile.batch_id),
    ]
    for model, col in cascade_tables:
        try:
            await db.execute(sa_delete(model).where(col == batch_id))
        except Exception:
            logger.debug("Skipping cascade delete for %s", model.__tablename__, exc_info=True)

    await db.delete(batch)
    await db.commit()
    logger.info("Batch %s deleted by user %s (role=%s)", batch_id, current.get("user_id"), role)
    return {"deleted": batch_id}


@router.post("/batches/{batch_id}/export/final-pdf")
async def export_batch_final_pdf(
    batch_id: str,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    batch = await _find_batch(db, batch_id, current)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")
    # Mark the batch export status as pending; the worker will pick it up
    batch.export_status = "pending"
    await db.commit()
    return {
        "batch_id": batch_id,
        "export_status": "pending",
        "message": "Final PDF export has been queued.",
    }


@router.get("/batches/{batch_id}/export/excel")
async def export_batch_excel(
    batch_id: str,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    """Export doc units metadata as an Excel file (归档文件目录.xlsx)."""
    import shutil
    import tempfile

    batch = await _find_batch(db, batch_id, current)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")

    versions = await _current_doc_versions_by_batch(db, batch_id)
    if not versions:
        raise HTTPException(status_code=404, detail="No document units found for this batch.")

    from app.services.excel_export import HEADERS, init_excel, append_to_excel

    tmp_dir = tempfile.mkdtemp(prefix="archive_excel_")
    excel_path = str(Path(tmp_dir) / f"batch_{batch_id}_归档文件目录.xlsx")

    try:
        init_excel(excel_path)

        from app.domains.archive.archive_no_utils import archive_no_to_storage_path

        all_page_ids = [pid for v in versions.values() for pid in (v.page_ids_json or [])]
        page_map = await _page_records_by_ids(db, all_page_ids)

        # 预加载源文件，构建 page_index → archive_path 映射
        source_files = (
            await db.execute(
                select(SourceFile)
                .where(SourceFile.batch_id == batch_id)
                .order_by(SourceFile.created_at)
            )
        ).scalars().all()
        _pi_to_ap: dict[int, str] = {}
        _offset = 0
        for sf in source_files:
            ap = _parse_archive_path(sf.original_filename)
            for pi in range(_offset, _offset + (sf.page_count or 0)):
                _pi_to_ap[pi] = ap
            _offset += sf.page_count or 0

        for version in sorted(versions.values(), key=lambda v: (v.sort_index, v.created_at or _utc_now())):
            metadata = dict(version.metadata_json or {})
            page_ids = list(version.page_ids_json or [])
            page_records_local = [page_map[pid] for pid in page_ids if pid in page_map]
            page_count = len(page_ids) or max(0, int(version.end_page or 0) - int(version.start_page or 0) + 1)

            _arch_no = metadata.get("archive_no", "")
            if not _is_valid_archive_no(_arch_no):
                _arch_no = ""
            _sp = metadata.get("storage_path", "")
            if not _sp and _arch_no:
                _sp = archive_no_to_storage_path(_arch_no)
            if not _sp and page_records_local:
                _sp = _pi_to_ap.get(page_records_local[0].page_index, "")

            fields = {h: "" for h in HEADERS}
            fields["档号"] = _arch_no
            fields["文号"] = metadata.get("doc_no", "")
            fields["责任者"] = metadata.get("responsible", "") or metadata.get("responsible_party", "")
            fields["题名"] = metadata.get("title", "")
            fields["日期"] = metadata.get("date", "")
            fields["页数"] = str(page_count) if page_count else ""
            fields["密级"] = metadata.get("classification", "")
            fields["存放路径"] = _sp
            fields["备注"] = metadata.get("remark", "") or metadata.get("notes", "")

            append_to_excel(excel_path, fields)

        return FileResponse(
            excel_path,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename=f"batch_{batch_id}_归档文件目录.xlsx",
            background=None,
        )
    except Exception:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise


@router.get("/batches/{batch_id}/export/tree-zip")
async def export_batch_tree_zip(
    batch_id: str,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    """Export doc units as a ZIP with 5-level directory structure.

    Each document's page images are placed under its storage_path, e.g.:
        WS/2024/D30/0156/page_001.jpg
    """
    import shutil
    import tempfile
    import zipfile

    batch = await _find_batch(db, batch_id, current)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")

    versions = await _current_doc_versions_by_batch(db, batch_id)
    if not versions:
        raise HTTPException(status_code=404, detail="No document units found for this batch.")

    from app.domains.archive.archive_no_utils import archive_no_to_storage_path

    # Collect all page IDs and load page records
    all_page_ids = [pid for v in versions.values() for pid in (v.page_ids_json or [])]
    page_map = await _page_records_by_ids(db, all_page_ids)

    # 预加载源文件，构建 page_index → archive_path 映射
    source_files = (
        await db.execute(
            select(SourceFile)
            .where(SourceFile.batch_id == batch_id)
            .order_by(SourceFile.created_at)
        )
    ).scalars().all()
    _pi_to_ap: dict[int, str] = {}
    _offset = 0
    for sf in source_files:
        ap = _parse_archive_path(sf.original_filename)
        for pi in range(_offset, _offset + (sf.page_count or 0)):
            _pi_to_ap[pi] = ap
        _offset += sf.page_count or 0

    # Build ZIP in temp directory
    tmp_dir = tempfile.mkdtemp(prefix="archive_export_")
    zip_path = Path(tmp_dir) / f"batch_{batch_id}_archive.zip"
    missing_count = 0

    try:
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for version in sorted(versions.values(), key=lambda v: (v.sort_index, v.created_at or _utc_now())):
                metadata = dict(version.metadata_json or {})
                page_ids_local = list(version.page_ids_json or [])
                page_records_local = [page_map[pid] for pid in page_ids_local if pid in page_map]

                _arch_no = metadata.get("archive_no", "")
                if not _is_valid_archive_no(_arch_no):
                    _arch_no = ""
                storage_path = metadata.get("storage_path", "")
                if not storage_path and _arch_no:
                    storage_path = archive_no_to_storage_path(_arch_no)
                if not storage_path and page_records_local:
                    storage_path = _pi_to_ap.get(page_records_local[0].page_index, "")
                if not storage_path:
                    storage_path = "未分类"
                storage_path = storage_path.strip("/")

                for idx, pid in enumerate(page_ids_local):
                    page = page_map.get(pid)
                    if not page:
                        continue
                    # Prefer original image, fall back to preview
                    img_path_str = page.image_uri or page.preview_uri
                    if not img_path_str:
                        missing_count += 1
                        continue
                    img_path = Path(img_path_str)
                    if not img_path.exists():
                        missing_count += 1
                        continue
                    ext = img_path.suffix or ".jpg"
                    # Name file as archive_no-NNN or page_NNN if no archive_no
                    if _arch_no:
                        safe_arch = _arch_no.replace("/", "-").replace("\\", "-")
                        arc_name = f"{storage_path}/{safe_arch}-{idx + 1:03d}{ext}"
                    else:
                        arc_name = f"{storage_path}/page_{idx + 1:03d}{ext}"
                    zf.write(str(img_path), arc_name)

        if missing_count:
            logger.warning("[%s] export tree-zip: %d page images not found", batch_id, missing_count)

        return FileResponse(
            str(zip_path),
            media_type="application/zip",
            filename=f"batch_{batch_id}_archive.zip",
            background=None,
        )
    except Exception:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise


@router.get("/batches/{batch_id}/pages/{page_id}/image")
async def get_batch_page_image(
    batch_id: str,
    page_id: str,
    variant: str = Query("preview"),
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    """Serve a single page's preview or original image."""
    batch = await _find_batch(db, batch_id, current)
    if not batch:
        # 如果用户有关联该批次的审核任务，也允许访问页面图片
        has_review_access = False
        user_id = current.get("user_id")
        tenant_id = _tenant_id(current)
        if user_id and tenant_id:
            review_task = (await db.execute(
                select(ReviewTask.id).where(
                    ReviewTask.batch_id == batch_id,
                    ReviewTask.tenant_id == tenant_id,
                ).limit(1)
            )).scalar_one_or_none()
            if review_task:
                # 同租户下存在该批次的审核任务，允许访问
                batch = (await db.execute(
                    select(BatchRecord).where(BatchRecord.batch_id == batch_id).limit(1)
                )).scalar_one_or_none()
                has_review_access = batch is not None
        if not has_review_access:
            raise HTTPException(status_code=404, detail="Batch not found.")
    page = (
        await db.execute(
            select(PageRecord)
            .where(PageRecord.page_id == page_id, PageRecord.batch_id == batch_id)
            .limit(1)
        )
    ).scalar_one_or_none()
    if not page:
        raise HTTPException(status_code=404, detail="Page not found.")
    normalized_variant = str(variant or "preview").strip().lower()
    if normalized_variant == "source":
        image_path_str = page.image_uri or page.preview_uri
    else:
        image_path_str = page.preview_uri or page.image_uri
    if not image_path_str:
        raise HTTPException(status_code=404, detail="No image available for this page.")
    image_path = Path(image_path_str)
    if not image_path.exists():
        raise HTTPException(status_code=404, detail="Image file not found on disk.")
    suffix = image_path.suffix.lower()
    media_type = {
        ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".png": "image/png", ".bmp": "image/bmp",
        ".tif": "image/tiff", ".tiff": "image/tiff",
        ".webp": "image/webp",
    }.get(suffix, "image/jpeg")
    return FileResponse(str(image_path), media_type=media_type)


def _cut_around(text: str, keyword: str, context: int = 50) -> str:
    """从 text 中截取 keyword 附近的片段。前面最多 15 字符（确保关键词在可见区域），后面 context 字符。"""
    idx = text.lower().find(keyword.lower())
    if idx < 0:
        return text[:context * 2] if text else ""
    pre = min(15, idx)
    start = max(0, idx - pre)
    end = min(len(text), idx + len(keyword) + context)
    snippet = text[start:end].replace("\n", " ")
    return ("..." if start > 0 else "") + snippet + ("..." if end < len(text) else "")


def _build_snippet_from_task(task: OCRTask, keyword: str) -> str:
    """从 OCRTask 的多个字段中生成搜索片段（参照 ocr3-master 多层级逻辑）。"""
    lowered = keyword.lower()

    # 优先级 1：full_text
    if task.full_text and lowered in task.full_text.lower():
        return _cut_around(task.full_text, keyword)

    # 优先级 2：result_json 中的 regions / lines
    if task.result_json:
        pages = task.result_json if isinstance(task.result_json, list) else [task.result_json]
        for p in pages:
            if not isinstance(p, dict):
                continue
            for region in p.get("regions", []):
                content = str(region.get("content", "") or "")
                if lowered in content.lower():
                    return _cut_around(content, keyword)
            for line in p.get("lines", []):
                text = str(line.get("text", "") or "")
                if lowered in text.lower():
                    return _cut_around(text, keyword)

    # 优先级 3：文件名
    if lowered in (task.filename or "").lower():
        return f"文件名匹配：{task.filename}"

    return ""


@router.get("/fulltext-search")
async def fulltext_search(
    q: str = Query(..., min_length=1, description="搜索关键词"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
):
    """全文检索：在 OCR 全文、页面文本、结构化内容和元数据中搜索关键词。"""
    from sqlalchemy import func as sa_func, distinct, String as SAString, cast, or_

    tenant_id = current.get("tenant_id", "default")
    is_platform = effective_role(current) == "sys_admin"
    keyword = f"%{q}%"

    # ── 1. 搜索 OCRTask（full_text + result_json + filename），参照 ocr3-master ──
    task_condition = or_(
        OCRTask.filename.ilike(keyword),
        OCRTask.full_text.ilike(keyword),
        cast(OCRTask.result_json, SAString).ilike(keyword),
    )
    task_stmt = select(distinct(OCRTask.batch_id)).where(task_condition, OCRTask.batch_id.isnot(None))
    if not is_platform:
        task_stmt = task_stmt.where(OCRTask.tenant_id == tenant_id)
    task_batch_ids = set((await db.execute(task_stmt)).scalars().all()) - {None, ""}

    # 同时拿到匹配的 task_id（通过 task_id 关联 ArchiveRecord）
    task_id_stmt = select(distinct(OCRTask.id)).where(task_condition)
    if not is_platform:
        task_id_stmt = task_id_stmt.where(OCRTask.tenant_id == tenant_id)
    content_task_ids = set((await db.execute(task_id_stmt)).scalars().all())

    # ── 2. 搜索 PageRecord.ocr_text ──
    page_stmt = select(distinct(PageRecord.batch_id)).where(PageRecord.ocr_text.ilike(keyword))
    page_batch_ids = set((await db.execute(page_stmt)).scalars().all()) - {None, ""}

    # ── 3. 搜索 ArchiveRecord 元数据 ──
    meta_stmt = (
        select(distinct(ArchiveRecord.batch_id))
        .where(
            (ArchiveRecord.title.ilike(keyword))
            | (ArchiveRecord.doc_no.ilike(keyword))
            | (ArchiveRecord.responsible.ilike(keyword))
            | (ArchiveRecord.archive_no.ilike(keyword))
            | (ArchiveRecord.remarks.ilike(keyword))
        )
    )
    if not is_platform:
        meta_stmt = meta_stmt.where(ArchiveRecord.tenant_id == tenant_id)
    meta_batch_ids = set((await db.execute(meta_stmt)).scalars().all()) - {None, ""}

    # ── 4. 通过 task_id 找到额外的 ArchiveRecord ──
    extra_batch_ids: set[str] = set()
    if content_task_ids:
        extra_stmt = (
            select(distinct(ArchiveRecord.batch_id))
            .where(ArchiveRecord.task_id.in_(content_task_ids), ArchiveRecord.batch_id.isnot(None))
        )
        extra_batch_ids = set((await db.execute(extra_stmt)).scalars().all()) - {None, ""}

    content_batch_ids = task_batch_ids | page_batch_ids | extra_batch_ids
    all_batch_ids = content_batch_ids | meta_batch_ids

    if not all_batch_ids:
        return {"items": [], "total": 0, "page": page, "page_size": page_size, "q": q}

    # ── 5. 查询匹配的 archive_records ──
    ar_stmt = select(ArchiveRecord).where(ArchiveRecord.batch_id.in_(all_batch_ids))
    if not is_platform:
        ar_stmt = ar_stmt.where(ArchiveRecord.tenant_id == tenant_id)
    ar_stmt = ar_stmt.order_by(desc(ArchiveRecord.created_at))

    total_count = (await db.execute(
        select(sa_func.count()).select_from(ar_stmt.subquery())
    )).scalar() or 0

    ar_stmt = ar_stmt.offset((page - 1) * page_size).limit(page_size)
    records = (await db.execute(ar_stmt)).scalars().all()

    # ── 6. 批量预取 snippet 所需的 OCRTask（避免 N+1 查询）──
    needed_batch_ids = {r.batch_id for r in records if r.batch_id in content_batch_ids}
    needed_task_ids = {r.task_id for r in records if r.task_id and r.task_id in content_task_ids}

    snippet_tasks: dict[int, OCRTask] = {}
    if needed_task_ids:
        rows_t = (await db.execute(select(OCRTask).where(OCRTask.id.in_(needed_task_ids)))).scalars().all()
        snippet_tasks = {t.id: t for t in rows_t}

    # 按 batch_id 预取一个匹配的 OCRTask（用于 task_id 不在 content_task_ids 的情况）
    batch_task_map: dict[str, OCRTask] = {}
    unfetched_batches = (needed_batch_ids & task_batch_ids) - {t.batch_id for t in snippet_tasks.values() if t.batch_id}
    if unfetched_batches:
        rows_bt = (await db.execute(
            select(OCRTask).where(OCRTask.batch_id.in_(unfetched_batches), task_condition)
        )).scalars().all()
        for t in rows_bt:
            if t.batch_id and t.batch_id not in batch_task_map:
                batch_task_map[t.batch_id] = t

    # ── 7. 为每条记录生成 snippet + match_page ──
    items = []
    for r in records:
        snippet = ""
        match_source = "metadata"
        match_page = 0  # 0-based page index

        if r.batch_id in content_batch_ids:
            match_source = "content"

            task_for_snippet = snippet_tasks.get(r.task_id) if r.task_id else None
            if not task_for_snippet and r.batch_id:
                task_for_snippet = batch_task_map.get(r.batch_id)

            if task_for_snippet:
                snippet = _build_snippet_from_task(task_for_snippet, q)

            # 从 PageRecord 获取匹配页码（始终查询以确定 match_page）
            if r.batch_id in page_batch_ids:
                page_row = (await db.execute(
                    select(PageRecord.page_index, PageRecord.ocr_text)
                    .where(PageRecord.batch_id == r.batch_id, PageRecord.ocr_text.ilike(keyword))
                    .order_by(PageRecord.page_index.asc())
                    .limit(1)
                )).first()
                if page_row:
                    match_page = page_row[0] or 0
                    if not snippet:
                        snippet = _cut_around(page_row[1], q)

        items.append({
            "record_id": r.id,
            "archive_no": r.archive_no,
            "doc_no": r.doc_no,
            "title": r.title,
            "responsible": r.responsible,
            "date": r.date,
            "classification": r.classification,
            "pages": r.pages,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "batch_id": r.batch_id,
            "storage_path": r.storage_path,
            "extra_fields_json": r.extra_fields_json,
            "match_source": match_source,
            "snippet": snippet,
            "match_page": match_page,
        })

    return {"items": items, "total": total_count, "page": page, "page_size": page_size, "q": q}


@router.get("/batches/{batch_id}/searchable-pdf")
async def get_batch_searchable_pdf(
    batch_id: str,
    include_stamp: bool = False,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    """生成并下载双层可检索 PDF。

    当批次仅含 1 个文档时直接返回 PDF；
    含多个文档时返回 ZIP（每个文档一个 PDF）。

    Parameters
    ----------
    include_stamp : bool
        是否在每个文档 PDF 开头插入归档章页（默认 False）
    """
    import asyncio
    import shutil
    import tempfile
    import zipfile

    batch = await _find_batch(db, batch_id, current)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")

    from app.services.export_service import _fetch_image_bytes, _build_searchable_pdf_bytes_sync

    # 按文档分组页面
    versions = await _current_doc_versions_by_batch(db, batch_id)
    all_page_ids = [pid for v in versions.values() for pid in (v.page_ids_json or [])]
    page_map = await _page_records_by_ids(db, all_page_ids)

    # 如果没有文档版本记录，回退到按 page_index 全量加载
    if not versions:
        all_pages = (
            await db.execute(
                select(PageRecord)
                .where(PageRecord.batch_id == batch_id)
                .order_by(PageRecord.page_index.asc())
            )
        ).scalars().all()
        if not all_pages:
            raise HTTPException(status_code=404, detail="No pages found for this batch.")
        page_map = {p.page_id: p for p in all_pages}
        # 构造单文档占位
        from types import SimpleNamespace
        fake_ver = SimpleNamespace(
            doc_id="all", sort_index=0, created_at=None,
            page_ids_json=[p.page_id for p in all_pages],
            metadata_json={}, archive_no=None,
        )
        versions = {"all": fake_ver}

    async def _load_entry(page: PageRecord) -> dict[str, Any]:
        img_uri = page.image_uri or page.preview_uri
        img_bytes = await _fetch_image_bytes(img_uri or "") if img_uri else None
        return {
            "image_bytes": img_bytes or b"",
            "ocr_blocks": dict(page.ocr_blocks_json or {}),
        }

    # 按 sort_index 排序文档
    sorted_versions = sorted(versions.values(), key=lambda v: (v.sort_index, str(v.created_at or "")))

    # 为每个文档生成 PDF
    doc_pdfs: list[tuple[str, bytes]] = []  # (filename, pdf_bytes)
    for ver in sorted_versions:
        page_ids_local = list(ver.page_ids_json or [])
        doc_pages = [page_map[pid] for pid in page_ids_local if pid in page_map]
        if not doc_pages:
            continue
        entries = await asyncio.gather(*[_load_entry(p) for p in doc_pages])
        page_entries = [e for e in entries if e["image_bytes"]]
        if not page_entries:
            continue
        pdf_bytes = await asyncio.to_thread(_build_searchable_pdf_bytes_sync, list(entries))

        metadata = dict(getattr(ver, "metadata_json", None) or {})
        archive_no = metadata.get("archive_no") or getattr(ver, "archive_no", "") or ""
        title = metadata.get("title", "")

        # 插入归档章页
        if include_stamp and archive_no and _is_valid_archive_no(archive_no):
            try:
                from app.domains.archive.stamp_generator import overlay_stamp_on_first_page
                doc_page_count = len(page_ids_local)
                pdf_bytes = overlay_stamp_on_first_page(pdf_bytes, archive_no, doc_page_count)
            except Exception as exc:
                logger.warning("[%s] 归档章生成失败 doc=%s: %s", batch_id, ver.doc_id, exc)

        # 文件名：优先使用档号，其次标题，最后文档ID
        safe_name = (archive_no or title or ver.doc_id or "doc").replace("/", "_").replace("\\", "_").replace(":", "_")
        if len(safe_name) > 80:
            safe_name = safe_name[:80]
        doc_pdfs.append((f"{safe_name}.pdf", pdf_bytes))

    if not doc_pdfs:
        raise HTTPException(status_code=404, detail="No page images available.")

    from starlette.background import BackgroundTask

    # 单文档：直接返回 PDF
    if len(doc_pdfs) == 1:
        tmp = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
        try:
            tmp.write(doc_pdfs[0][1])
            tmp.flush()
        finally:
            tmp.close()

        def _cleanup_pdf():
            try:
                Path(tmp.name).unlink(missing_ok=True)
            except Exception:
                pass

        return FileResponse(
            tmp.name,
            media_type="application/pdf",
            filename=f"{doc_pdfs[0][0]}",
            background=BackgroundTask(_cleanup_pdf),
        )

    # 多文档：打包为 ZIP
    tmp_dir = tempfile.mkdtemp(prefix="searchable_pdf_")
    zip_path = Path(tmp_dir) / f"batch_{batch_id}_searchable_pdfs.zip"
    try:
        # 去重文件名
        used_names: dict[str, int] = {}
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for name, pdf_data in doc_pdfs:
                if name in used_names:
                    used_names[name] += 1
                    stem, ext = name.rsplit(".", 1) if "." in name else (name, "pdf")
                    name = f"{stem}_{used_names[name]}.{ext}"
                else:
                    used_names[name] = 0
                zf.writestr(name, pdf_data)
    except Exception:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise

    def _cleanup_zip():
        try:
            shutil.rmtree(tmp_dir, ignore_errors=True)
        except Exception:
            pass

    return FileResponse(
        str(zip_path),
        media_type="application/zip",
        filename=f"batch_{batch_id}_searchable_pdfs.zip",
        background=BackgroundTask(_cleanup_zip),
    )


@router.get("/batches/{batch_id}/source-pdf")
async def get_batch_source_pdf(
    batch_id: str,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    """Serve the source or artifact PDF for a batch (used by the review workbench preview)."""
    batch = await _find_batch(db, batch_id, current)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")

    storage_path: str | None = None

    # Prefer the generated artifact PDF (final or draft output)
    artifact_urls = await _batch_pdf_urls_by_batch(db, [batch_id])
    storage_path = artifact_urls.get(batch_id)

    # Fall back to the original source file
    if not storage_path:
        source_file = (
            await db.execute(
                select(SourceFile)
                .where(SourceFile.batch_id == batch_id)
                .where(SourceFile.mime_type.ilike("%pdf%"))
                .order_by(SourceFile.created_at)
                .limit(1)
            )
        ).scalar_one_or_none()
        if source_file and source_file.storage_uri:
            storage_path = source_file.storage_uri

    if not storage_path:
        raise HTTPException(status_code=404, detail="No PDF file is available for this batch yet.")

    pdf_path = Path(storage_path)
    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="PDF file not found on disk.")

    return FileResponse(str(pdf_path), media_type="application/pdf")


# ── Notifications ──────────────────────────────────────────────────────────

async def _create_notification(
    db: AsyncSession,
    *,
    user_id: int,
    tenant_id: str,
    type: str = "info",
    title: str,
    content: str | None = None,
    link: str | None = None,
) -> UserNotification:
    n = UserNotification(
        user_id=user_id,
        tenant_id=tenant_id,
        type=type,
        title=title,
        content=content,
        link=link,
    )
    db.add(n)
    return n


@router.get("/notifications")
async def list_notifications(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    unread_only: bool = Query(False),
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    user_id = int(current.get("user_id") or 0)
    if not user_id:
        return {"items": [], "total": 0, "unread": 0}
    stmt = select(UserNotification).where(
        UserNotification.user_id == user_id,
    ).order_by(desc(UserNotification.created_at))
    if unread_only:
        stmt = stmt.where(UserNotification.is_read == False)  # noqa: E712
    all_items = (await db.execute(stmt)).scalars().all()
    total = len(all_items)
    start = (page - 1) * page_size
    items = all_items[start:start + page_size]
    unread = sum(1 for n in all_items if not n.is_read) if not unread_only else total
    return {
        "items": [
            {
                "id": n.id,
                "type": n.type,
                "title": n.title,
                "content": n.content,
                "link": n.link,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat() if n.created_at else None,
            }
            for n in items
        ],
        "total": total,
        "unread": unread,
    }


@router.get("/notifications/unread-count")
async def get_unread_count(
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, int]:
    user_id = int(current.get("user_id") or 0)
    if not user_id:
        return {"count": 0}
    rows = (await db.execute(
        select(UserNotification.id).where(
            UserNotification.user_id == user_id,
            UserNotification.is_read == False,  # noqa: E712
        )
    )).scalars().all()
    return {"count": len(rows)}


@router.post("/notifications/{notification_id}/read")
async def mark_notification_read(
    notification_id: int,
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    user_id = int(current.get("user_id") or 0)
    n = (await db.execute(
        select(UserNotification).where(
            UserNotification.id == notification_id,
            UserNotification.user_id == user_id,
        ).limit(1)
    )).scalar_one_or_none()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found.")
    n.is_read = True
    await db.commit()
    return {"status": "ok"}


@router.post("/notifications/read-all")
async def mark_all_read(
    current: dict[str, Any] = Depends(require_auth),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    user_id = int(current.get("user_id") or 0)
    if not user_id:
        return {"status": "ok"}
    unread = (await db.execute(
        select(UserNotification).where(
            UserNotification.user_id == user_id,
            UserNotification.is_read == False,  # noqa: E712
        )
    )).scalars().all()
    for n in unread:
        n.is_read = True
    await db.commit()
    return {"status": "ok"}
