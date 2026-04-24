"""
共享档号提取与路径工具（Develop.md §10 混合策略）。

优先级（从高到低）：
1. 文件名/文件路径解析出的档号
2. OCR 文本显式标签候选（如"档号：..."）
3. OCR 结构化编号候选
4. assign_archive_numbers 回退到 numbering_rules 或 {batch_id}-{serial}
"""
from __future__ import annotations

import re
from pathlib import PurePosixPath, PureWindowsPath

__all__ = [
    "extract_archive_no_from_filename",
    "extract_archive_no_from_path",
    "extract_archive_no",
    "archive_no_to_storage_path",
]


# ---------------------------------------------------------------------------
# 文件夹层级 → 档号
# ---------------------------------------------------------------------------

def extract_archive_no_from_path(file_path: str) -> str:
    """从文件夹层级解析档号。

    支持结构如：.../WS/2024/D30/0156/... → WS·2024·D30-0156
    """
    if not file_path:
        return ""
    # 兼容 Windows/Linux 路径
    try:
        parts = PureWindowsPath(file_path).parts
    except Exception:
        parts = PurePosixPath(file_path).parts
    for i in range(len(parts) - 1):
        upper = parts[i].upper()
        if upper in ("WS", "KJ") and i + 3 < len(parts):
            year_part = parts[i + 1]
            retention_part = parts[i + 2]
            item_no_part = parts[i + 3]
            if re.fullmatch(r"\d{4}", year_part) and re.fullmatch(r"[A-Za-z]\d+[A-Za-z]?", retention_part):
                if re.fullmatch(r"\d+", item_no_part):
                    return f"{upper}·{year_part}·{retention_part}-{item_no_part}"
    return ""


# ---------------------------------------------------------------------------
# 文件名 → 档号
# ---------------------------------------------------------------------------

def extract_archive_no_from_filename(filename: str) -> str:
    """从文件名 stem 解析档号。

    支持模式：
      WS·2024·D30-0156-001.jpg → WS·2024·D30-0156（去除末尾页码后缀）
      KJ-A-2023-B1-0005-002.tif → KJ-A-2023-B1-0005
    """
    if not filename:
        return ""
    # 取 stem（去扩展名），用 PurePosixPath 避免 Windows 反斜线问题
    stem = PurePosixPath(filename).stem.strip()
    if not stem:
        return ""

    normalized = re.sub(r"\s+", "", stem)
    normalized = (
        normalized
        .replace("\uff1f", "·")
        .replace("?", "·")
        .replace("\uff0e\uff0e", "·")
    )

    # WS 系列：WS·2024·D30-0156 或 WS.2024.D30-0156
    ws_match = re.match(
        r"^(WS[·.]?\d{4}[·.]?[A-Z]\d+-\d+(?:-\d+)?)", normalized, re.IGNORECASE
    )
    if ws_match:
        candidate = ws_match.group(1)
        compact = candidate.replace("·", ".")
        # 去除末尾页码后缀（如 -001）
        page_suffix_match = re.match(
            r"^(WS[.]?\d{4}[.]?[A-Z]\d+-\d+)-(\d{1,4})$", compact, re.IGNORECASE
        )
        if page_suffix_match:
            return page_suffix_match.group(1).replace(".", "·")
        return candidate

    # KJ 系列：KJ-A-2023-B1-0005
    kj_match = re.match(r"^(KJ(?:-[A-Za-z0-9]+){4,})$", normalized, re.IGNORECASE)
    if kj_match:
        candidate = kj_match.group(1)
        parts = candidate.split("-")
        # 去除末尾页码后缀
        if len(parts) >= 6 and parts[-1].isdigit():
            return "-".join(parts[:-1])
        return candidate

    # WS legacy：WS·2024·D30·0156（用 · 分隔而非 -）
    legacy_ws_match = re.match(
        r"^(WS[·.]?\d{4}[·.]?[A-Z]\d+[·.]\d+)", normalized, re.IGNORECASE
    )
    if legacy_ws_match:
        return legacy_ws_match.group(1)

    # KJ 通配：至少 5 段
    if re.match(r"^(KJ[-].*)", normalized, re.IGNORECASE):
        parts_list = normalized.split("-")
        if len(parts_list) >= 5:
            return "-".join(parts_list[:5])

    return ""


# ---------------------------------------------------------------------------
# 综合提取：文件名优先，路径兜底
# ---------------------------------------------------------------------------

def extract_archive_no(filename: str, file_path: str = "") -> str:
    """综合提取档号：文件名优先，文件夹层级兜底。"""
    result = extract_archive_no_from_filename(filename)
    if result:
        return result
    return extract_archive_no_from_path(file_path)


# ---------------------------------------------------------------------------
# 档号 → 5 级存放路径
# ---------------------------------------------------------------------------

def archive_no_to_storage_path(archive_no: str) -> str:
    """将档号转换为 5 级存放路径。

    Examples:
        WS·2024·D30-0156  → /WS/2024/D30/0156
        WS.2024.D10-0001  → /WS/2024/D10/0001
        KJ-A-2023-B1-0005 → /KJ/A/2023/B1/0005
    """
    if not archive_no:
        return ""
    normalized = (
        archive_no.strip()
        .replace("·", ".")
        .replace("\uff1f", ".")
        .replace("?", ".")
        .replace("\uff0e\uff0e", ".")
    )
    m = re.match(r"^([A-Za-z]{2})[.]?(\d{4})[.]?([A-Za-z]\d+[A-Za-z]?)[-.]?(\d+)$", normalized)
    if m:
        category, year, retention, item_no = m.groups()
        return f"/{category.upper()}/{year}/{retention.upper()}/{item_no.zfill(4)}"
    parts = re.split(r"[-.]", normalized)
    if len(parts) >= 5:
        return "/" + "/".join(
            p.upper() if not p.isdigit() else p.zfill(4) if i == len(parts) - 1 else p
            for i, p in enumerate(parts[:5])
        )
    return ""
