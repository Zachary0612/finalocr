"""
Page Processing Domain — 页面处理领域服务。

负责：
- 图像预处理
- OCR 调用
- 版面分析
- pHash / 页面相似度
- 候选字段提取（标题/日期/文号候选）
- 首页得分和重复页得分计算

这是计算面最基础的一层，为分件提供原始感知数据。
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import pathlib
import re
import tempfile
from typing import Any

from sqlalchemy import select

from app.db.database import async_session
from app.db.models import PageRecord

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# 候选字段提取（从 OCR 文本中识别标题/日期/文号候选）
# ---------------------------------------------------------------------------

_DATE_PATTERNS = [
    re.compile(r"\d{4}[年\-/]\d{1,2}[月\-/]\d{1,2}日?"),
    re.compile(r"\d{4}年\d{1,2}月"),
]

_DOC_NO_PATTERNS = [
    re.compile(r"[\u4e00-\u9fa5]{2,6}[〔\[\u3010\uff08(]\d{4}[〕\]\u3011\uff09)]\d+\u53f7"),
    re.compile(r"[A-Za-z]{1,6}[〔\[\u3010\uff08(]?\d{4}[〕\]\u3011\uff09)]?\d+\u53f7?"),
    # 期刊/会议纪要式文号：2024年第13期、第13期
    re.compile(r"\d{4}\s*年\s*第\s*\d+\s*期"),
    re.compile(r"第\s*\d+\s*期"),
]

# 责任者（发文机关）提取模式
_RESPONSIBLE_LABEL_PATTERN = re.compile(
    r"(?:发文机关|主办|承办|主送|报送|发布机构)[\s：:]+(.{2,30})"
)
_ORG_SUFFIX_PATTERN = re.compile(
    r"^([\u4e00-\u9fa5]{2,20}(?:委员会|办公室|研究院|管理局|人民政府|局|委|办|部|院|厅|处|中心|公司|集团|学校|医院|协会|学会))$"
)

# 档号提取模式
_ARCHIVE_NO_LABEL_PATTERN = re.compile(
    r"(?:档\s*号|案卷号|归档号)[\s：:]+([A-Za-z0-9\u4e00-\u9fa5][A-Za-z0-9·.\-/]{4,40})"
)
_ARCHIVE_NO_STRUCT_PATTERN = re.compile(
    r"(?<![A-Za-z0-9])([A-Za-z0-9]{1,8}[\-·.][A-Za-z0-9]{1,8}(?:[\-·.][A-Za-z0-9]{1,8}){1,5})(?![A-Za-z0-9])"
)


def extract_candidates_from_text(ocr_text: str) -> dict[str, list[str]]:
    """从 OCR 文本中提取日期、文号、责任者候选。"""
    if not ocr_text:
        return {"dates": [], "doc_nos": [], "title_lines": [], "responsible_parties": [], "archive_nos": []}

    lines = [l.strip() for l in ocr_text.splitlines() if l.strip()]

    dates = []
    for pat in _DATE_PATTERNS:
        dates.extend(pat.findall(ocr_text))

    doc_nos = []
    # 仅从前 10 行的短行（< 60 字符）中提取文号，避免正文中引用的
    # 其他文件文号被误提取为本页文号（如 "根据XXX〔2024〕60号要求..."）
    for line in lines[:10]:
        if len(line) > 60:
            continue
        for pat in _DOC_NO_PATTERNS:
            doc_nos.extend(pat.findall(line))

    # 前 10 行中长度在 6-80 字符的行作为标题候选
    title_lines = [l for l in lines[:10] if 6 <= len(l) <= 80]

    # 责任者（发文机关）提取：显式标签 + 组织后缀匹配
    responsible_parties: list[str] = []
    for m in _RESPONSIBLE_LABEL_PATTERN.finditer(ocr_text):
        val = m.group(1).strip()
        if val:
            responsible_parties.append(val)
    if not responsible_parties:
        for line in lines[:8]:
            m = _ORG_SUFFIX_PATTERN.match(line)
            if m:
                responsible_parties.append(m.group(1))

    # 档号提取：显式标签优先，回退到结构化模式（仅前 5 行，避免误匹配正文）
    archive_nos: list[str] = []
    for m in _ARCHIVE_NO_LABEL_PATTERN.finditer(ocr_text):
        val = m.group(1).strip().rstrip("。，;；")
        if val:
            archive_nos.append(val)
    if not archive_nos:
        for line in lines[:5]:
            m = _ARCHIVE_NO_STRUCT_PATTERN.search(line)
            if m:
                candidate = m.group(1)
                # 排除日期误匹配（如 2024-01-15）
                if any(dp.fullmatch(candidate) for dp in _DATE_PATTERNS):
                    continue
                parts = re.split(r"[\-·.]", candidate)
                digit_parts = sum(1 for p in parts if p.isdigit())
                if len(parts) >= 3 and digit_parts >= 2:
                    archive_nos.append(candidate)

    return {
        "dates": list(dict.fromkeys(dates)),
        "doc_nos": list(dict.fromkeys(doc_nos)),
        "title_lines": title_lines[:3],
        "responsible_parties": list(dict.fromkeys(responsible_parties))[:3],
        "archive_nos": list(dict.fromkeys(archive_nos))[:2],
    }


def compute_phash_hex(image_bytes: bytes) -> str | None:
    """计算图像的感知哈希（pHash）。需要 imagehash + Pillow。"""
    try:
        import io
        import imagehash
        from PIL import Image
        img = Image.open(io.BytesIO(image_bytes)).convert("L")
        return str(imagehash.phash(img))
    except Exception:
        logger.debug("pHash computation failed, falling back to sha256 prefix")
        return None


def compute_sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def score_first_page(ocr_text: str, candidates: dict[str, list[str]]) -> float:
    """
    简单启发式：估算此页是否为新件首页。
    返回 0.0–1.0 得分，越高越可能是首页。
    """
    score = 0.0
    if not ocr_text:
        return score

    lines = [l.strip() for l in ocr_text.splitlines() if l.strip()]
    if not lines:
        return score

    # 有文号则强烈暗示首页
    if candidates.get("doc_nos"):
        score += 0.45

    # 有日期
    if candidates.get("dates"):
        score += 0.20

    # 有标题候选（较短的行居中或出现在开头）
    if candidates.get("title_lines"):
        score += 0.20

    # 有发文机关/责任者候选（首页通常包含机关名称）
    if candidates.get("responsible_parties"):
        score += 0.10

    # 首行文字较短（通常单独成行的标题）
    first_line = lines[0] if lines else ""
    if 4 <= len(first_line) <= 30:
        score += 0.15

    return min(score, 1.0)


def score_duplicate_page(phash_a: str | None, phash_b: str | None) -> float:
    """
    通过 pHash 汉明距离估算两页相似度。
    返回 0.0–1.0，越高越相似（越可能是重复页）。
    """
    if not phash_a or not phash_b:
        return 0.0
    try:
        import imagehash
        h1 = imagehash.hex_to_hash(phash_a)
        h2 = imagehash.hex_to_hash(phash_b)
        distance = h1 - h2
        # pHash 64 位，距离 0 = 完全相同，距离 > 15 认为不相似
        return max(0.0, 1.0 - distance / 16.0)
    except Exception:
        return 0.0


# ---------------------------------------------------------------------------
# Page schema 构建
# ---------------------------------------------------------------------------

def build_page_schema(
    *,
    page_id: str,
    batch_id: str,
    page_index: int,
    image_uri: str,
    ocr_text: str,
    ocr_blocks: dict[str, Any] | None,
    layout_type: str | None,
    phash: str | None,
    first_page_score: float,
    duplicate_score: float,
    candidates: dict[str, list[str]],
) -> dict[str, Any]:
    """构建标准化的 page schema，作为下游分件和排序的输入。"""
    file_path = str(image_uri or "").strip()
    filename = pathlib.Path(file_path).name if file_path else ""
    return {
        "page_id": page_id,
        "batch_id": batch_id,
        "page_index": page_index,
        "image_uri": image_uri,
        "file_path": file_path,
        "filename": filename,
        "ocr_text": ocr_text,
        "ocr_blocks": ocr_blocks or {},
        "layout_type": layout_type or "unknown",
        "phash": phash,
        "first_page_score": first_page_score,
        "duplicate_score": duplicate_score,
        "candidates": candidates,
    }


async def compute_phash_from_uri(image_uri: str) -> str | None:
    """
    从 MinIO image_uri 拉取图像并计算 pHash（降级模式）。

    优先从 MinIO 拉取；若 URI 为本地路径则直接读取。
    需要 imagehash + Pillow 已安装。
    """
    import asyncio

    image_uri = str(image_uri or "").strip()
    if not image_uri:
        return None

    image_bytes: bytes | None = None

    if image_uri.startswith("s3://") or "/" in image_uri:
        # 尝试通过内部 storage service 拉取（非阻塞）
        try:
            from app.infrastructure.storage import fetch_object_bytes
            image_bytes = await asyncio.to_thread(fetch_object_bytes, image_uri)
        except Exception:
            logger.debug("fetch_object_bytes failed for uri=%s", image_uri)

    if image_bytes is None:
        # 回退：本地路径
        import pathlib
        p = pathlib.Path(image_uri)
        if p.exists() and p.is_file():
            image_bytes = p.read_bytes()

    if not image_bytes:
        return None

    return await asyncio.to_thread(compute_phash_hex, image_bytes)


async def _load_batch_pages(batch_id: str) -> list[PageRecord]:
    async with async_session() as session:
        result = await session.execute(
            select(PageRecord)
            .where(PageRecord.batch_id == batch_id)
            .order_by(PageRecord.page_index.asc())
        )
        return list(result.scalars().all())


async def _materialize_storage_uri(storage_uri: str | None) -> tuple[str | None, str | None]:
    raw = str(storage_uri or "").strip()
    if not raw:
        return None, None

    candidate = pathlib.Path(raw)
    if candidate.exists():
        return str(candidate), None

    try:
        from app.infrastructure.storage import fetch_object_bytes

        data = await asyncio.to_thread(fetch_object_bytes, raw)
    except Exception:
        logger.debug("Unable to materialize storage uri: %s", raw)
        return None, None

    suffix = candidate.suffix or ".png"
    handle = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    try:
        handle.write(data)
        handle.flush()
    finally:
        handle.close()
    return handle.name, handle.name


def _cleanup_temp_path(path: str | None) -> None:
    if not path:
        return
    try:
        pathlib.Path(path).unlink(missing_ok=True)
    except Exception:
        logger.debug("Failed to cleanup temp path: %s", path)


def _normalize_page_ids(page_ids: list[str] | None) -> set[str]:
    return {str(page_id).strip() for page_id in (page_ids or []) if str(page_id).strip()}


async def preprocess_pages(*, batch_id: str, page_ids: list[str]) -> int:
    """Apply lightweight preprocessing and persist preview URIs for selected pages.

    Returns the number of pages successfully processed.
    """
    from app.infrastructure.storage import put_object_bytes
    from app.utils.image_preprocess import cleanup_preprocessed_image, preprocess_image

    selected_ids = _normalize_page_ids(page_ids)

    async with async_session() as session:
        result = await session.execute(
            select(PageRecord)
            .where(PageRecord.batch_id == batch_id)
            .order_by(PageRecord.page_index.asc())
        )
        pages = list(result.scalars().all())

        updated = 0
        for page in pages:
            if selected_ids and page.page_id not in selected_ids:
                continue
            if not page.image_uri:
                continue

            source_path, cleanup_source = await _materialize_storage_uri(page.image_uri)
            if not source_path:
                continue

            processed_path: str | None = None
            try:
                processed_path = await asyncio.to_thread(preprocess_image, source_path, "review_preview")
                payload = await asyncio.to_thread(pathlib.Path(processed_path).read_bytes)
                preview_uri = f"archive/preprocessed/{batch_id}/{page.page_id}.png"
                page.preview_uri = await asyncio.to_thread(put_object_bytes, preview_uri, payload)
                updated += 1
            except Exception:
                logger.exception("preprocess_pages failed for batch=%s page_id=%s", batch_id, page.page_id)
            finally:
                if processed_path:
                    await asyncio.to_thread(cleanup_preprocessed_image, source_path, processed_path)
                _cleanup_temp_path(cleanup_source)

        if updated:
            await session.commit()
        return updated


async def run_ocr_pages(*, batch_id: str, page_ids: list[str]) -> int:
    """Run OCR for selected pages and persist text/block results into PageRecord.

    Returns the number of pages successfully processed.
    """
    from app.core.ocr_engine import ocr_image_basic
    from app.ocr.facade import ocr_document
    from app.utils.image_preprocess import cleanup_preprocessed_image, preprocess_image

    selected_ids = _normalize_page_ids(page_ids)

    async with async_session() as session:
        result = await session.execute(
            select(PageRecord)
            .where(PageRecord.batch_id == batch_id)
            .order_by(PageRecord.page_index.asc())
        )
        pages = list(result.scalars().all())

        updated = 0
        for page in pages:
            if selected_ids and page.page_id not in selected_ids:
                continue

            source_uri = page.image_uri or page.preview_uri
            source_path, cleanup_source = await _materialize_storage_uri(source_uri)
            if not source_path:
                logger.warning(
                    "run_ocr_pages: cannot materialize image for batch=%s page_id=%s uri=%s",
                    batch_id, page.page_id, source_uri,
                )
                if not page.ocr_blocks_json:
                    page.ocr_blocks_json = {"error": "image_not_found", "warning": f"无法获取页面图片: {source_uri or '(空)'}"}
                    page.layout_type = "ocr_failed"
                    updated += 1
                continue

            ocr_input_path = source_path
            processed_for_ocr: str | None = None
            try:
                document_result = {}
                ocr_result = {}
                fallback_warning = ""
                try:
                    document_result = await asyncio.to_thread(ocr_document, source_path, "baidu_vl")
                    pages_payload = list(document_result.get("pages") or [])
                    ocr_result = dict(pages_payload[0] or {}) if pages_payload else {}
                    ocr_result["mode"] = document_result.get("mode") or "baidu_vl"
                    if document_result.get("fallback_mode"):
                        ocr_result["fallback_mode"] = document_result.get("fallback_mode")
                    if document_result.get("warning"):
                        ocr_result["warning"] = document_result.get("warning")
                    if not ocr_result.get("regions") and not ocr_result.get("lines"):
                        raise RuntimeError("structured OCR returned empty payload")
                except Exception as vl_exc:
                    fallback_warning = str(vl_exc)
                    logger.warning(
                        "run_ocr_pages: VL/baidu OCR unavailable for batch=%s page_id=%s, trying layout OCR",
                        batch_id,
                        page.page_id,
                        exc_info=True,
                    )
                    try:
                        document_result = await asyncio.to_thread(ocr_document, source_path, "layout")
                        pages_payload = list(document_result.get("pages") or [])
                        ocr_result = dict(pages_payload[0] or {}) if pages_payload else {}
                        ocr_result["mode"] = document_result.get("mode") or "layout"
                        ocr_result["fallback_mode"] = "layout"
                        if document_result.get("warning"):
                            ocr_result["warning"] = document_result.get("warning")
                        elif fallback_warning:
                            ocr_result["warning"] = fallback_warning
                        if not ocr_result.get("regions") and not ocr_result.get("lines"):
                            raise RuntimeError("layout OCR returned empty payload")
                    except Exception:
                        logger.warning(
                            "run_ocr_pages: layout OCR unavailable for batch=%s page_id=%s, falling back to basic OCR",
                            batch_id,
                            page.page_id,
                            exc_info=True,
                        )
                        try:
                            processed_for_ocr = await asyncio.to_thread(preprocess_image, source_path, "opencv_document")
                            ocr_input_path = processed_for_ocr or source_path
                        except Exception:
                            logger.warning(
                                "run_ocr_pages: basic OCR preprocessing unavailable for batch=%s page_id=%s, using source image directly",
                                batch_id,
                                page.page_id,
                                exc_info=True,
                            )
                            processed_for_ocr = None
                            ocr_input_path = source_path
                        ocr_result = await asyncio.to_thread(ocr_image_basic, ocr_input_path)
                        ocr_result["mode"] = "ocr"
                        ocr_result["fallback_mode"] = "ocr"
                        if fallback_warning:
                            ocr_result["warning"] = fallback_warning
                lines = [line for line in (ocr_result.get("lines") or []) if str(line.get("text") or "").strip()]
                page_regions = [region for region in (ocr_result.get("regions") or []) if isinstance(region, dict)]
                region_texts = [str(region.get("content") or "").strip() for region in page_regions if str(region.get("content") or "").strip()]
                page.ocr_text = document_result.get("full_text") or "\n".join(region_texts or [str(line.get("text") or "").strip() for line in lines])
                page.ocr_blocks_json = ocr_result
                # Store source image dimensions in OCR result for frontend bbox alignment
                try:
                    from PIL import Image as _PILImage
                    _src_img = await asyncio.to_thread(_PILImage.open, source_path)
                    ocr_result["ocr_image_width"], ocr_result["ocr_image_height"] = _src_img.size
                    _src_img.close()
                    page.ocr_blocks_json = ocr_result
                except Exception:
                    pass
                page.layout_type = "mixed" if page_regions else ("text" if lines else "ocr_only")
                logger.info(
                    "run_ocr_pages: batch=%s page_id=%s mode=%s fallback=%s regions=%d lines=%d layout_type=%s",
                    batch_id,
                    page.page_id,
                    ocr_result.get("mode") or "",
                    ocr_result.get("fallback_mode") or "",
                    len(page_regions),
                    len(lines),
                    page.layout_type,
                )
                updated += 1
            except Exception as _ocr_exc:
                logger.exception("run_ocr_pages failed for batch=%s page_id=%s", batch_id, page.page_id)
                page.ocr_blocks_json = {"error": "ocr_failed", "warning": f"OCR处理失败: {type(_ocr_exc).__name__}: {str(_ocr_exc)[:200]}"}
                page.layout_type = "ocr_failed"
                updated += 1
            finally:
                if processed_for_ocr:
                    await asyncio.to_thread(cleanup_preprocessed_image, source_path, processed_for_ocr)
                _cleanup_temp_path(cleanup_source)

        if updated:
            await session.commit()
        return updated


async def extract_page_features(*, batch_id: str, page_ids: list[str]) -> int:
    """Compute page-level candidates, first-page score, pHash, and duplicate score.

    Returns the number of pages successfully processed.
    """
    selected_ids = _normalize_page_ids(page_ids)

    async with async_session() as session:
        result = await session.execute(
            select(PageRecord)
            .where(PageRecord.batch_id == batch_id)
            .order_by(PageRecord.page_index.asc())
        )
        pages = list(result.scalars().all())

        phash_cache: dict[str, str | None] = {}

        async def ensure_phash(page: PageRecord) -> str | None:
            if page.page_id in phash_cache:
                return phash_cache[page.page_id]
            phash_value = page.phash
            if not phash_value:
                phash_value = await compute_phash_from_uri(page.preview_uri or page.image_uri or "")
            phash_cache[page.page_id] = phash_value
            return phash_value

        updated = 0
        for index, page in enumerate(pages):
            if selected_ids and page.page_id not in selected_ids:
                continue

            ocr_text = page.ocr_text or ""
            candidates = extract_candidates_from_text(ocr_text)
            first_page_score = score_first_page(ocr_text, candidates)
            phash_value = await ensure_phash(page)

            duplicate_score = 0.0
            if index > 0:
                prev_phash = await ensure_phash(pages[index - 1])
                duplicate_score = score_duplicate_page(prev_phash, phash_value)

            page.candidates_json = candidates
            page.first_page_score = first_page_score
            page.phash = phash_value
            page.duplicate_score = duplicate_score
            if not page.layout_type and ocr_text.strip():
                page.layout_type = "text"
            updated += 1

        if updated:
            await session.commit()
        return updated
