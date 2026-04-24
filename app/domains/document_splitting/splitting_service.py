"""
Document Splitting Domain — 自动分件领域服务。

核心能力：
- 基于页面关系分析、OCR 文本、版面特征，识别件边界
- 生成初步件集合（draft doc schema）
- 评估分件置信度和风险点
- 输出需要人工审核的边界候选

遵循 Develop.md 阶段 4：自动分件
"""

from __future__ import annotations

import logging
import re
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path, PureWindowsPath
from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from app.domains.archive.archive_no_utils import extract_archive_no, archive_no_to_storage_path
from app.services.document_family import (
    infer_document_family_from_text,
    infer_title_hint,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# 评分常量（来源: document_boundary_engine.py）
# ---------------------------------------------------------------------------
STRONG_MERGE_SCORE = 0.72
AMBIGUOUS_SCORE_LOW = 0.46
HARD_SPLIT_SCORE = 0.34
JOIN_GAIN_BASELINE = 0.58
MAX_SEGMENT_LENGTH = 30
RELATED_TITLE_THRESHOLD = 0.15

CONTINUATION_FAMILIES = {"budget", "contract", "drawing", "minutes"}

ATTACHMENT_START_MARKERS = (
    "附件", "附表", "附图", "实施要求", "验收单",
    "确认单", "营业执照", "资质证书", "报价表",
)
END_OF_DOCUMENT_MARKERS = (
    "签字盖章后生效", "本合同及附件", "本协议及附件",
    "合同附件", "均具有同等法律效力",
    "可向甲方所在地人民法院提起诉讼",
)
CONTINUATION_PATTERNS = (
    re.compile(r"^\s*(?:第[一二三四五六七八九十百零\d]+条)"),
    re.compile(r"^\s*(?:[（(]?[一二三四五六七八九十百零\d]+[）).、])"),
    re.compile(r"^\s*(?:\d+[.)、])"),
)
ENTITY_PATTERNS = (
    re.compile(r"(?:甲方|乙方|丙方|项目名称|工程名称|项目编号|工程地点|户名|开户行)[:：]?\s*([^\n，。；;]{2,48})"),
    re.compile(r"([\u4e00-\u9fffA-Za-z0-9（）()·\-.]{4,48}(?:有限公司|集团|银行|支行|剧院|学校|学院|中心|事务所))"),
)
_PUNCT_PATTERN = re.compile(r"[\s,.;:!?\-_/\\，。；：！？（）()《》【】\[\]]+")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_ARCHIVE_STAMP_KEYWORDS: frozenset[str] = frozenset({"全宗号", "件号", "页数", "门类"})
_ARCHIVE_STAMP_MIN_KEYWORDS = 2


# ---------------------------------------------------------------------------
# 文本 / 实体 / 归档章 工具函数
# ---------------------------------------------------------------------------

def _coerce_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _normalize_text(value: Any) -> str:
    return _PUNCT_PATTERN.sub("", _coerce_text(value)).lower()


def _strip_html(value: str) -> str:
    return _HTML_TAG_RE.sub(" ", _coerce_text(value))


def _first_chars(value: str, length: int = 240) -> str:
    plain = re.sub(r"\s+", " ", _strip_html(value))
    return plain[:length].strip()


def _last_chars(value: str, length: int = 240) -> str:
    plain = re.sub(r"\s+", " ", _strip_html(value))
    return plain[-length:].strip()


def _extract_entities(value: str) -> frozenset[str]:
    text = _strip_html(value)
    entities: set[str] = set()
    for pattern in ENTITY_PATTERNS:
        for match in pattern.findall(text):
            candidate = _normalize_text(match)[:48]
            if len(candidate) >= 4:
                entities.add(candidate)
    return frozenset(entities)


def _jaccard(left: frozenset[str], right: frozenset[str]) -> float:
    if not left or not right:
        return 0.0
    union = left | right
    if not union:
        return 0.0
    return round(len(left & right) / float(len(union)), 4)


def _starts_with_continuation(value: str) -> bool:
    text = _first_chars(value, 80)
    if not text:
        return False
    if any(pattern.search(text) for pattern in CONTINUATION_PATTERNS):
        return True
    continuation_keywords = (
        "验收合格", "剩余", "质保金", "付款方式",
        "若乙方", "甲方通过", "乙方应当", "权在",
        "会议强调", "会议要求", "会议传达", "出席", "请假",
    )
    return any(keyword in text for keyword in continuation_keywords)


def _starts_with_attachment(value: str) -> bool:
    text = _first_chars(value, 40)
    return any(text.startswith(marker) for marker in ATTACHMENT_START_MARKERS)


def _starts_with_archive_stamp(value: str) -> bool:
    """检测页面是否以归档章开头（全宗号/件号/页数/门类等关键词）。"""
    first = _first_chars(value, 200)
    count = sum(1 for kw in _ARCHIVE_STAMP_KEYWORDS if kw in first)
    return count >= _ARCHIVE_STAMP_MIN_KEYWORDS


def _ends_formal_closure(value: str) -> bool:
    text = _last_chars(value, 240)
    return any(marker in text for marker in END_OF_DOCUMENT_MARKERS)


def _text_similarity(left_text: str, right_text: str) -> float:
    left_sig = _normalize_text(left_text)[:3000]
    right_sig = _normalize_text(right_text)[:3000]
    if not left_sig or not right_sig:
        return 0.0
    return round(SequenceMatcher(a=left_sig, b=right_sig).ratio(), 4)


def _title_similarity(left_title: str, right_title: str) -> float:
    ln = _normalize_text(left_title)
    rn = _normalize_text(right_title)
    if not ln or not rn:
        return 0.0
    return round(SequenceMatcher(a=ln, b=rn).ratio(), 4)


def _field_overlap_score(
    left_candidates: dict[str, list[str]],
    right_candidates: dict[str, list[str]],
) -> float:
    """计算两页候选字段的重叠度。"""
    matches: list[float] = []
    l_doc_nos = set(left_candidates.get("doc_nos") or [])
    r_doc_nos = set(right_candidates.get("doc_nos") or [])
    if l_doc_nos and r_doc_nos:
        matches.append(1.0 if l_doc_nos & r_doc_nos else 0.0)

    l_resp = set(left_candidates.get("responsible_parties") or [])
    r_resp = set(right_candidates.get("responsible_parties") or [])
    if l_resp and r_resp:
        matches.append(1.0 if l_resp & r_resp else 0.0)

    l_dates = set(left_candidates.get("dates") or [])
    r_dates = set(right_candidates.get("dates") or [])
    if l_dates and r_dates:
        matches.append(1.0 if l_dates & r_dates else 0.0)

    if not matches:
        return 0.0
    return round(sum(matches) / len(matches), 4)


def _get_archive_nos(page: dict[str, Any]) -> list[str]:
    nos = list((page.get("candidates") or {}).get("archive_nos") or [])
    if nos:
        return nos
    # 回退：从文件名 / 文件路径提取档号（去掉页序号部分）
    filename = str(page.get("original_filename") or page.get("filename") or "").strip()
    file_path = str(page.get("file_path") or page.get("image_uri") or "").strip()
    if filename:
        # 取 basename 防止路径前缀干扰
        try:
            basename = PureWindowsPath(filename).name
        except Exception:
            basename = filename.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
        candidate = extract_archive_no(basename, file_path)
        if candidate:
            return [candidate]
    elif file_path:
        candidate = extract_archive_no("", file_path)
        if candidate:
            return [candidate]
    return []


def _get_title_hint(page: dict[str, Any]) -> str:
    hint = page.get("_title_hint") or ""
    if hint:
        return hint
    ocr_text = page.get("ocr_text") or ""
    return infer_title_hint(ocr_text) if ocr_text else ""


def _get_document_family(page: dict[str, Any]) -> str:
    family = page.get("_document_family") or ""
    if family:
        return family
    ocr_text = page.get("ocr_text") or ""
    title_hint = _get_title_hint(page)
    return infer_document_family_from_text(title_hint=title_hint, full_text=ocr_text)


# ---------------------------------------------------------------------------
# 源字段推导
# ---------------------------------------------------------------------------

def _derive_doc_source_fields(doc_pages: list[dict[str, Any]]) -> tuple[str, str, str, str]:
    archive_no = ""
    storage_path = ""
    filename = ""
    file_path = ""

    for page in doc_pages:
        page_file_path = str(page.get("file_path") or page.get("source_path") or page.get("image_uri") or "").strip()
        page_filename = str(page.get("filename") or page.get("source_filename") or page.get("original_filename") or "").strip()
        if not page_filename and page_file_path:
            page_filename = Path(page_file_path).name

        if not filename and page_filename:
            filename = page_filename
        if not file_path and page_file_path:
            file_path = page_file_path

        candidate = str(page.get("archive_no") or "").strip()
        if not candidate:
            candidate = extract_archive_no(page_filename, page_file_path)
        if not candidate:
            for item in (page.get("candidates") or {}).get("archive_nos", []):
                candidate = str(item or "").strip()
                if candidate:
                    break

        if candidate:
            archive_no = candidate
            storage_path = archive_no_to_storage_path(candidate)
            if page_filename:
                filename = page_filename
            if page_file_path:
                file_path = page_file_path
            break

    return archive_no, storage_path, filename, file_path


@dataclass
class BoundaryCandidate:
    """件边界候选：相邻两页之间可能的新件开始。"""
    left_page_index: int
    right_page_index: int
    is_boundary: bool
    confidence: float
    reason: str
    signals: dict[str, Any] = field(default_factory=dict)
    needs_review: bool = False


@dataclass
class DraftDoc:
    """草稿件：分件后的初步件对象。"""
    tmp_doc_id: str
    batch_id: str
    start_page: int        # 0-based
    end_page: int          # 0-based inclusive
    page_ids: list[str]
    confidence: float
    doc_type_guess: str    # correspondence/report/form/other
    boundary_reason: str
    status: str = "draft"  # draft/review_required/confirmed
    archive_no: str = ""   # 从文件名/路径/OCR 提取的档号
    storage_path: str = "" # 从档号生成的存放路径
    filename: str = ""     # 原始文件名
    file_path: str = ""    # 原始文件路径 / storage_uri


# ---------------------------------------------------------------------------
# 页面数据准备（将 page dict 增强为含分析结论的 PreparedPage）
# ---------------------------------------------------------------------------

# 从文件名提取档号前缀和页序号
_PAGE_NO_TAIL_RE = re.compile(r'[-_](\d{1,4})$')

def _extract_prefix_and_page_no(page: dict[str, Any]) -> tuple[str, int]:
    """从页面 dict 提取档号前缀(prefix)和页序号(page_no)。

    prefix 用于将同一档号的页面分到同一组进行边界评分；
    page_no 用于计算 page_gap（连续页给予额外合并加分）。

    Examples:
      filename="0156/WS·2024·D30-0156-001.jpg" → ("WS·2024·D30-0156", 1)
      filename="KJ-JJ-2017-02-001-000.jpg" → ("KJ-JJ-2017-02-001", 0)
    """
    archive_nos = _get_archive_nos(page)
    prefix = archive_nos[0] if archive_nos else ""

    filename = str(page.get("original_filename") or page.get("filename") or "").strip()
    if filename:
        try:
            stem = PureWindowsPath(filename).stem
        except Exception:
            stem = filename.rsplit(".", 1)[0] if "." in filename else filename
        m = _PAGE_NO_TAIL_RE.search(stem)
        if m:
            return prefix, int(m.group(1))
    return prefix, page.get("page_index", 0)


@dataclass
class _PreparedPage:
    """经过预分析的页面，含文本签名、实体、语义标记等。"""
    page: dict[str, Any]
    prefix: str = ""
    page_no: int = 0
    text_signature: str = ""
    entity_tokens: frozenset[str] = field(default_factory=frozenset)
    title_hint: str = ""
    document_family: str = ""
    starts_attachment: bool = False
    starts_continuation: bool = False
    ends_formal_closure: bool = False
    starts_archive_stamp: bool = False


def _prepare_page(page: dict[str, Any]) -> _PreparedPage:
    ocr_text = page.get("ocr_text") or ""
    title_hint = _get_title_hint(page)
    document_family = _get_document_family(page)
    text = _strip_html(ocr_text)
    combined = " ".join([title_hint, text])
    prefix, page_no = _extract_prefix_and_page_no(page)
    return _PreparedPage(
        page=page,
        prefix=prefix,
        page_no=page_no,
        text_signature=_normalize_text(text)[:3000],
        entity_tokens=_extract_entities(combined),
        title_hint=title_hint,
        document_family=document_family,
        starts_attachment=_starts_with_attachment(combined),
        starts_continuation=_starts_with_continuation(text or title_hint),
        ends_formal_closure=_ends_formal_closure(text),
        starts_archive_stamp=_starts_with_archive_stamp(text),
    )


# ---------------------------------------------------------------------------
# 多维度边界评分（迁移自 document_boundary_engine._score_boundary）
# ---------------------------------------------------------------------------

def _score_boundary_signal(
    left: _PreparedPage,
    right: _PreparedPage,
    *,
    page_gap: int = 1,
) -> tuple[bool, str, float, dict[str, Any]]:
    """
    多维度评分判断两页之间是否为件边界。
    返回 (is_boundary, reason, same_doc_score, signals_dict)。
    same_doc_score 越高，越倾向于同一件（合并）；越低，越倾向于分件。

    page_gap: 右页 page_no - 左页 page_no（默认1=连续页）。
    与 legacy document_boundary_engine._score_boundary 对齐。
    """
    pa = left.page
    pb = right.page
    left_cands = pa.get("candidates") or {}
    right_cands = pb.get("candidates") or {}

    # ── 基础信号计算 ──
    visual_similarity = pb.get("duplicate_score", 0.0)
    text_sim = _text_similarity(pa.get("ocr_text") or "", pb.get("ocr_text") or "")
    title_sim = _title_similarity(left.title_hint, right.title_hint)
    entity_overlap = _jaccard(left.entity_tokens, right.entity_tokens)
    field_overlap = _field_overlap_score(left_cands, right_cands)

    # 档号
    left_archive_nos = _get_archive_nos(pa)
    right_archive_nos = _get_archive_nos(pb)
    left_archive_no = _normalize_text(left_archive_nos[0]) if left_archive_nos else ""
    right_archive_no = _normalize_text(right_archive_nos[0]) if right_archive_nos else ""
    same_archive_no = bool(left_archive_no and left_archive_no == right_archive_no)

    # 文档族
    same_family = bool(left.document_family and left.document_family == right.document_family)
    same_continuation_family = same_family and left.document_family in CONTINUATION_FAMILIES
    weak_semantic_signal = (
        text_sim <= 0.05
        and title_sim <= 0.05
        and entity_overlap <= 0.05
        and field_overlap <= 0.05
    )

    # ── 加权基础分 ──
    score = (
        (visual_similarity * 0.30)
        + (text_sim * 0.18)
        + (title_sim * 0.12)
        + (entity_overlap * 0.16)
        + (field_overlap * 0.12)
        + (0.12 if same_archive_no else 0.0)
        + (0.08 if same_family else 0.0)
    )

    bonuses: list[str] = []
    penalties: list[str] = []

    # ── 奖励项 ──
    if same_archive_no:
        bonuses.append("档号一致")

    if same_continuation_family:
        score += 0.18
        bonuses.append(f"同属{left.document_family}类材料")

    if entity_overlap >= 0.25:
        score += 0.10
        bonuses.append("项目/主体信息连续")

    if page_gap == 1 and visual_similarity >= 0.92 and not right.starts_attachment:
        if weak_semantic_signal:
            score += 0.46
            bonuses.append("相邻页视觉版式高度一致")
        else:
            score += 0.10
            bonuses.append("相邻页视觉连续")

    if left.starts_continuation or right.starts_continuation:
        score += 0.16
        bonuses.append("续页语义明显")

    if title_sim >= 0.62:
        score += 0.06
        bonuses.append("题名相近")
    elif same_continuation_family and page_gap == 1 and title_sim >= RELATED_TITLE_THRESHOLD:
        score += 0.08
        bonuses.append("题名存在关联")

    if same_continuation_family and page_gap == 1 and not right.starts_attachment:
        score += 0.18
        bonuses.append("相邻页材料脉络连续")

    if right.starts_archive_stamp:
        if same_archive_no and page_gap == 1:
            score += 0.52
            bonuses.append("同档号含归档章（封面末置，同件号）")
        else:
            score -= 0.55
            penalties.append("后页含归档章，为新文件起始")
    elif same_archive_no and page_gap == 1:
        score += 0.52
        bonuses.append("同档号连续页（同件号）")
    elif page_gap == 1 and left.prefix and re.match(r'(?:WS|KJ)', left.prefix, re.IGNORECASE):
        score += 0.30
        bonuses.append("档案编号连续页（同件号）")

    # ── 惩罚项 ──
    if page_gap > 1:
        gap_penalty = min(0.24, (page_gap - 1) * 0.12)
        score -= gap_penalty
        penalties.append(f"页码存在跳跃(gap={page_gap})")

    if left.document_family and right.document_family and left.document_family != right.document_family:
        score -= 0.22
        penalties.append("材料类型切换明显")

    if right.starts_attachment and left.ends_formal_closure:
        score -= 0.32
        penalties.append("前页已结束且后页为附件/新表单起始")

    if right.starts_attachment and not same_family:
        score -= 0.18
        penalties.append("后页出现附件或新表单起始")

    if (
        visual_similarity <= 0.18
        and entity_overlap <= 0.05
        and text_sim <= 0.05
        and not (same_continuation_family and page_gap == 1)
        and not (same_archive_no and page_gap == 1)
    ):
        score -= 0.12
        penalties.append("视觉与文本都缺少连续信号")

    # ── 右页首页特征 ──
    first_page_score_b = pb.get("first_page_score", 0.0)

    # ── 文号变化是强分裂信号 ──
    doc_nos_a = set(left_cands.get("doc_nos") or [])
    doc_nos_b = set(right_cands.get("doc_nos") or [])
    if doc_nos_a and doc_nos_b and doc_nos_a.isdisjoint(doc_nos_b):
        # 右页首页特征不明显时，文号差异可能来自正文引用而非真正的新件，降低惩罚
        if first_page_score_b >= 0.50:
            score -= 0.40
            penalties.append("文号变化")
        else:
            score -= 0.15
            penalties.append("文号变化（右页首页特征弱，可能为引用）")

    # ── 右页首页特征惩罚（仅在非同档号时） ──
    if first_page_score_b >= 0.65 and not same_archive_no:
        score -= 0.25
        penalties.append(f"右页首页特征明显(score={first_page_score_b:.2f})")

    # ── 最终裁定 ──
    score = round(max(0.02, min(0.98, score)), 4)
    strong_split = (
        score <= HARD_SPLIT_SCORE
        or "前页已结束且后页为附件/新表单起始" in penalties
        or "后页含归档章，为新文件起始" in penalties
    )
    is_boundary = score < STRONG_MERGE_SCORE
    is_ambiguous = not (score >= STRONG_MERGE_SCORE) and score >= AMBIGUOUS_SCORE_LOW

    reason_parts: list[str] = []
    if bonuses:
        reason_parts.append("、".join(bonuses))
    if penalties:
        reason_parts.append("、".join(penalties))
    if not reason_parts:
        reason_parts.append("连续性信号不足")
    reason_parts.append(f"same_doc_score={score:.2f}")
    reason = "；".join(reason_parts)

    signals = {
        "visual_similarity": visual_similarity,
        "text_similarity": text_sim,
        "title_similarity": title_sim,
        "entity_overlap": entity_overlap,
        "field_overlap": field_overlap,
        "same_archive_no": same_archive_no,
        "same_family": same_family,
        "starts_attachment": right.starts_attachment,
        "ends_formal_closure": left.ends_formal_closure,
        "starts_continuation": bool(left.starts_continuation or right.starts_continuation),
        "starts_archive_stamp": right.starts_archive_stamp,
        "strong_split": strong_split,
        "same_document_score": score,
    }

    return is_boundary, reason, score, signals


# ---------------------------------------------------------------------------
# 上下文平滑（迁移自 document_boundary_engine._smooth_adjacent_decisions）
# ---------------------------------------------------------------------------

def _smooth_boundaries(prepared: list[_PreparedPage], candidates: list[BoundaryCandidate]) -> list[BoundaryCandidate]:
    """对相邻决策进行上下文平滑：如果中间一对得分偏低但前后都高，且文档族一致，则补强。"""
    if len(candidates) < 3:
        return candidates

    smoothed: list[BoundaryCandidate] = []
    for idx, bc in enumerate(candidates):
        updated_confidence = bc.confidence
        updated_reason = bc.reason
        updated_is_boundary = bc.is_boundary
        updated_needs_review = bc.needs_review

        if 0 < idx < len(candidates) - 1:
            prev_score = candidates[idx - 1].signals.get("same_document_score", 0)
            next_score = candidates[idx + 1].signals.get("same_document_score", 0)
            cur_score = bc.signals.get("same_document_score", 0)
            strong_split = bc.signals.get("strong_split", False)

            left_family = prepared[idx - 1].document_family if idx - 1 >= 0 else ""
            mid_family = prepared[idx].document_family if idx < len(prepared) else ""
            right_family = prepared[idx + 1].document_family if idx + 1 < len(prepared) else ""

            if (
                cur_score < 0.58
                and prev_score >= 0.78
                and next_score >= 0.78
                and left_family
                and left_family == mid_family == right_family
                and not strong_split
            ):
                boosted = round(min(0.79, cur_score + 0.16), 4)
                updated_confidence = boosted
                updated_is_boundary = boosted < STRONG_MERGE_SCORE
                updated_needs_review = AMBIGUOUS_SCORE_LOW <= boosted < STRONG_MERGE_SCORE
                updated_reason = f"{bc.reason}; 前后页连续上下文补强"

        smoothed.append(
            BoundaryCandidate(
                left_page_index=bc.left_page_index,
                right_page_index=bc.right_page_index,
                is_boundary=updated_is_boundary,
                confidence=updated_confidence,
                reason=updated_reason,
                signals=bc.signals,
                needs_review=updated_needs_review,
            )
        )
    return smoothed


def detect_boundaries(
    pages: list[dict[str, Any]],
) -> tuple[list[BoundaryCandidate], list[_PreparedPage]]:
    """
    对整卷页面逐对分析，生成边界候选列表（多维度评分 + 上下文平滑）。

    与 legacy document_boundary_engine.build_boundary_result 对齐：
    1. 先按 prefix（档号前缀）预分组
    2. 每组内按 page_no 排序，逐对评分时传入 page_gap
    3. 不同 prefix 之间的相邻页视为硬分界
    4. 组内应用上下文平滑

    pages: 按 page_index 排序的 page schema 列表。
    返回 (candidates, prepared) 元组，prepared 可传递给 split_into_draft_docs 以避免重复计算。
    """
    candidates: list[BoundaryCandidate] = []
    if len(pages) < 2:
        return candidates, [_prepare_page(p) for p in pages] if pages else []

    # 预处理
    prepared = [_prepare_page(p) for p in pages]

    # 按 prefix 分组（保留原始顺序索引以便回溯）
    prefix_groups: dict[str, list[int]] = defaultdict(list)  # prefix -> [index in prepared]
    for i, pp in enumerate(prepared):
        key = pp.prefix or "__no_prefix__"
        prefix_groups[key].append(i)

    # 在每个 prefix 组内按 page_no 排序并评分
    group_candidates: dict[str, list[BoundaryCandidate]] = {}
    group_prepared: dict[str, list[_PreparedPage]] = {}
    for prefix, indices in prefix_groups.items():
        members = sorted(indices, key=lambda idx: prepared[idx].page_no)
        if len(members) < 2:
            group_prepared[prefix] = [prepared[members[0]]]
            continue
        group_prepared[prefix] = [prepared[m] for m in members]
        grp_cands: list[BoundaryCandidate] = []
        for j in range(len(members) - 1):
            left = prepared[members[j]]
            right = prepared[members[j + 1]]
            page_gap = max(1, right.page_no - left.page_no)
            is_boundary, reason, same_doc_score, signals = _score_boundary_signal(
                left, right, page_gap=page_gap,
            )
            needs_review = AMBIGUOUS_SCORE_LOW <= same_doc_score < STRONG_MERGE_SCORE
            grp_cands.append(
                BoundaryCandidate(
                    left_page_index=left.page.get("page_index", members[j]),
                    right_page_index=right.page.get("page_index", members[j + 1]),
                    is_boundary=is_boundary,
                    confidence=same_doc_score,
                    reason=reason,
                    signals=signals,
                    needs_review=needs_review,
                )
            )
        # 组内上下文平滑
        grp_cands = _smooth_boundaries(group_prepared[prefix], grp_cands)
        group_candidates[prefix] = grp_cands

    # 直接收集所有组内候选（按 page_no 排序生成，不依赖 page_index 顺序匹配）
    for grp_cands_list in group_candidates.values():
        candidates.extend(grp_cands_list)

    # 在 page_index 相邻但 prefix 不同的页面之间插入硬分界
    for i in range(len(prepared) - 1):
        left_prefix = prepared[i].prefix or "__no_prefix__"
        right_prefix = prepared[i + 1].prefix or "__no_prefix__"
        if left_prefix != right_prefix:
            candidates.append(
                BoundaryCandidate(
                    left_page_index=prepared[i].page.get("page_index", i),
                    right_page_index=prepared[i + 1].page.get("page_index", i + 1),
                    is_boundary=True,
                    confidence=0.02,
                    reason="不同档号前缀，硬分界",
                    signals={"strong_split": True, "same_document_score": 0.02, "cross_prefix": True},
                    needs_review=False,
                )
            )

    return candidates, prepared


# ---------------------------------------------------------------------------
# DP 分组（移植自 legacy document_boundary_engine._segment_gain / _build_groups）
# ---------------------------------------------------------------------------

def _segment_gain(
    prepared: list[_PreparedPage],
    decisions: list[BoundaryCandidate],
    start: int,
    end: int,
) -> float:
    """计算将 prepared[start:end+1] 合为一组的增益分。"""
    if start == end:
        return 0.0

    relevant = decisions[start:end]
    gain = sum(d.confidence - JOIN_GAIN_BASELINE for d in relevant)

    families = [p.document_family for p in prepared[start:end + 1] if p.document_family]
    if len(families) >= 2:
        family_counter = Counter(families)
        dominant_family, dominant_count = family_counter.most_common(1)[0]
        if len(family_counter) == 1 and dominant_family in CONTINUATION_FAMILIES:
            gain += min(0.30, 0.05 * (end - start))
        elif dominant_count < len(families):
            gain -= 0.18

    shared_entities = prepared[start].entity_tokens & prepared[end].entity_tokens
    if len(shared_entities) >= 1:
        gain += 0.08

    if all(
        prepared[idx + 1].page_no - prepared[idx].page_no == 1
        for idx in range(start, end)
    ):
        gain += 0.05

    for d in relevant:
        if d.signals.get("strong_split"):
            gain -= 0.32

    for offset in range(start + 1, end + 1):
        if prepared[offset].starts_attachment and prepared[offset - 1].ends_formal_closure:
            gain -= 0.35

    return round(gain, 4)


def _build_groups_dp(
    prepared: list[_PreparedPage],
    decisions: list[BoundaryCandidate],
    max_segment_length: int = MAX_SEGMENT_LENGTH,
) -> list[list[_PreparedPage]]:
    """用动态规划找到最优分组（移植自 legacy _build_groups_for_sequence）。"""
    if not prepared:
        return []

    n = len(prepared)
    best_scores = [-10**9] * (n + 1)
    best_starts = [0] * (n + 1)
    best_scores[0] = 0.0

    for end in range(1, n + 1):
        best_score = -10**9
        best_start = end - 1
        lower = max(0, end - max_segment_length)
        for start in range(lower, end):
            candidate = best_scores[start] + _segment_gain(prepared, decisions, start, end - 1)
            if candidate > best_score:
                best_score = candidate
                best_start = start
        best_scores[end] = best_score
        best_starts[end] = best_start

    groups: list[list[_PreparedPage]] = []
    cursor = n
    while cursor > 0:
        start = best_starts[cursor]
        groups.append(prepared[start:cursor])
        cursor = start
    groups.reverse()
    return groups


def split_into_draft_docs(
    pages: list[dict[str, Any]],
    boundaries: list[BoundaryCandidate],
    batch_id: str,
    prepared: list[_PreparedPage] | None = None,
    max_segment_length: int = MAX_SEGMENT_LENGTH,
) -> list[DraftDoc]:
    """
    根据边界候选，使用 DP 分组将页面序列拆分为草稿件列表。

    与 legacy document_boundary_engine._build_groups_for_sequence 对齐：
    按 prefix 分组 → 组内 DP 求最优分段 → 生成 DraftDoc。

    prepared: 可选，由 detect_boundaries 返回的预处理列表，传入可避免重复计算。
    """
    if not pages:
        return []

    if prepared is None:
        prepared = [_prepare_page(p) for p in pages]

    # 按 prefix 分组
    prefix_groups: dict[str, list[int]] = defaultdict(list)
    for i, pp in enumerate(prepared):
        key = pp.prefix or "__no_prefix__"
        prefix_groups[key].append(i)

    # 为快速查找 boundary，建立 (left_idx, right_idx) → BoundaryCandidate 的映射
    bc_map: dict[tuple[int, int], BoundaryCandidate] = {}
    for bc in boundaries:
        bc_map[(bc.left_page_index, bc.right_page_index)] = bc

    docs: list[DraftDoc] = []

    for prefix, indices in prefix_groups.items():
        members = sorted(indices, key=lambda idx: prepared[idx].page_no)
        grp_prepared = [prepared[m] for m in members]

        # 收集组内 decisions（按组内顺序）
        grp_decisions: list[BoundaryCandidate] = []
        for j in range(len(members) - 1):
            left_pidx = prepared[members[j]].page.get("page_index", members[j])
            right_pidx = prepared[members[j + 1]].page.get("page_index", members[j + 1])
            bc = bc_map.get((left_pidx, right_pidx))
            if bc:
                grp_decisions.append(bc)
            else:
                # 没有对应的 boundary（不应该发生），创建一个中性的
                grp_decisions.append(
                    BoundaryCandidate(
                        left_page_index=left_pidx,
                        right_page_index=right_pidx,
                        is_boundary=True,
                        confidence=0.50,
                        reason="自动分组回退",
                        signals={"same_document_score": 0.50},
                        needs_review=True,
                    )
                )

        # DP 分组
        dp_groups = _build_groups_dp(grp_prepared, grp_decisions, max_segment_length)

        for group_pages in dp_groups:
            raw_pages = [pp.page for pp in group_pages]
            page_ids = [p["page_id"] for p in raw_pages]
            archive_no, storage_path, filename, file_path = _derive_doc_source_fields(raw_pages)

            # 计算组内置信度
            if len(group_pages) == 1:
                confidence = 0.80
            else:
                internal_scores = []
                for k in range(len(group_pages) - 1):
                    li = group_pages[k].page.get("page_index", 0)
                    ri = group_pages[k + 1].page.get("page_index", 0)
                    bc = bc_map.get((li, ri))
                    if bc:
                        internal_scores.append(bc.confidence)
                    else:
                        internal_scores.append(0.72)
                confidence = round(sum(internal_scores) / max(1, len(internal_scores)), 4)

            needs_review_flag = confidence < STRONG_MERGE_SCORE
            status = "review_required" if needs_review_flag else "draft"
            start_page = group_pages[0].page.get("page_index", 0)
            end_page = group_pages[-1].page.get("page_index", 0)

            boundary_reason = "批次首件"
            if start_page > 0:
                for bc in boundaries:
                    if bc.right_page_index == start_page:
                        boundary_reason = bc.reason
                        break

            docs.append(
                DraftDoc(
                    tmp_doc_id=f"tmp_{batch_id}_{uuid4().hex[:8]}",
                    batch_id=batch_id,
                    start_page=start_page,
                    end_page=end_page,
                    page_ids=page_ids,
                    confidence=confidence,
                    doc_type_guess="correspondence",
                    boundary_reason=boundary_reason,
                    status=status,
                    archive_no=archive_no,
                    storage_path=storage_path,
                    filename=filename,
                    file_path=file_path,
                )
            )

    # 按 start_page 排序
    docs.sort(key=lambda d: d.start_page)
    return docs


def assess_split_risk(docs: list[DraftDoc]) -> dict[str, Any]:
    """
    评估分件整体风险，决定是否需要阻塞 Final 轨进入人工审核。
    返回风险摘要，供工作流路由条件使用。
    """
    review_required = [d for d in docs if d.status == "review_required"]
    low_confidence = [d for d in docs if d.confidence < 0.55]

    needs_block = len(review_required) > 0 or len(low_confidence) > 0
    block_reason = []
    if review_required:
        block_reason.append(f"{len(review_required)} 件文档需要边界审核")
    if low_confidence:
        block_reason.append(f"{len(low_confidence)} 件文档置信度偏低（<0.55）")

    return {
        "total_docs": len(docs),
        "review_required_count": len(review_required),
        "low_confidence_count": len(low_confidence),
        "needs_final_block": needs_block,
        "block_reasons": block_reason,
        "review_doc_ids": [d.tmp_doc_id for d in review_required],
    }


def to_doc_schema(doc: DraftDoc) -> dict[str, Any]:
    """将 DraftDoc 转换为可序列化的 schema 字典。"""
    return {
        "tmp_doc_id": doc.tmp_doc_id,
        "batch_id": doc.batch_id,
        "start_page": doc.start_page,
        "end_page": doc.end_page,
        "page_ids": doc.page_ids,
        "confidence": doc.confidence,
        "doc_type_guess": doc.doc_type_guess,
        "boundary_reason": doc.boundary_reason,
        "status": doc.status,
        "archive_no": doc.archive_no,
        "storage_path": doc.storage_path,
        "filename": doc.filename,
        "file_path": doc.file_path,
    }
