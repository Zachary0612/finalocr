"""归档章 PDF 页生成器。

使用 PyMuPDF (fitz) 在 A4 页面顶部绘制红色归档章表格，
字段内容来自文档的档号元数据。

归档章表格结构：
┌────────┬──────────┬──────────┬──────┬──────┐
│ 全宗号 │ 门类·年度 │ 保管期限  │ 件号  │ 页数  │
├────────┼──────────┼──────────┼──────┼──────┤
│  (值)  │   (值)   │   (值)   │ (值) │ (值) │
└────────┴──────────┴──────────┴──────┴──────┘

特性：
- 自动按页面实际尺寸等比缩放（适配高 DPI 扫描件）
- 自动检测首页是否已有手工红色归档章，有则跳过叠加
"""

from __future__ import annotations

import logging
import re

import fitz  # type: ignore[import]

logger = logging.getLogger(__name__)


def parse_archive_no_for_stamp(archive_no: str) -> dict[str, str]:
    """将档号拆解为归档章需要的 5 个字段。

    示例: "WS·2024·D30-0156" → {
        fonds_code: "WS",
        category_year: "WS·2024",
        retention: "D30",
        item_no: "156",
    }
    """
    if not archive_no:
        return {}
    normalized = (
        archive_no.strip()
        .replace("\u00b7", ".")   # ·
        .replace("\uff1f", ".")
        .replace("?", ".")
    )
    # WS·2024·D30-0156  or  WS.2024.D10-0001
    m = re.match(r"^([A-Za-z]{1,10})[.]?(\d{4})[.]?([A-Za-z]\d+[A-Za-z]?)[-.]?(\d+)$", normalized)
    if m:
        fonds = m.group(1).upper()
        year = m.group(2)
        retention = m.group(3).upper()
        item_no = str(int(m.group(4)))  # strip leading zeros for display
        return {
            "fonds_code": fonds,
            "category_year": f"{fonds}\u00b7{year}",
            "retention": retention,
            "item_no": item_no,
        }
    return {}


# ── Drawing constants (基准：A4 @ 72dpi = 595pt) ───────────────────────────

_RED = (0.8, 0.1, 0.1)          # 红色 (RGB, 0-1)
_A4_WIDTH = 595.28               # A4 宽度 (pt)
_A4_HEIGHT = 841.89              # A4 高度 (pt)

# 基准表格尺寸 (pt)，以 A4 宽度为参考，匹配实体归档章（约 12cm 宽 × 3.5cm 高）
_BASE_COL_WIDTHS = [72, 100, 92, 76, 72]  # 合计 412pt ≈ 14.5cm
_BASE_ROW_HEIGHT = 44                      # 每行 ≈ 1.55cm
_BASE_HEADER_FONT_SIZE = 14
_BASE_DATA_FONT_SIZE = 17
_BASE_BORDER_WIDTH = 2.0


def _scale_for_page(page_width: float) -> float:
    """按页面宽度计算缩放因子（相对于 A4 标准宽度）。"""
    return max(page_width / _A4_WIDTH, 1.0)


def generate_archive_stamp_page(
    archive_no: str,
    page_count: int,
    *,
    page_width: float = _A4_WIDTH,
    page_height: float = _A4_HEIGHT,
) -> bytes:
    """生成含归档章的单页 PDF（bytes）。

    Parameters
    ----------
    archive_no : str
        完整档号，如 "WS·2024·D30-0156"
    page_count : int
        该文档的总页数
    page_width, page_height : float
        页面尺寸（pt），默认 A4

    Returns
    -------
    bytes
        单页 PDF 内容
    """
    parsed = parse_archive_no_for_stamp(archive_no)
    if not parsed:
        raise ValueError(f"无法解析档号: {archive_no}")

    s = _scale_for_page(page_width)
    col_widths = [w * s for w in _BASE_COL_WIDTHS]
    row_h = _BASE_ROW_HEIGHT * s
    header_fs = _BASE_HEADER_FONT_SIZE * s
    data_fs = _BASE_DATA_FONT_SIZE * s
    border_w = _BASE_BORDER_WIDTH * s

    doc = fitz.open()
    page = doc.new_page(width=page_width, height=page_height)

    font = fitz.Font("china-s")

    table_w = sum(col_widths)
    table_h = row_h * 2
    start_x = (page_width - table_w) / 2
    start_y = 60 * s

    shape = page.new_shape()
    outer = fitz.Rect(start_x, start_y, start_x + table_w, start_y + table_h)
    shape.draw_rect(outer)

    mid_y = start_y + row_h
    shape.draw_line(fitz.Point(start_x, mid_y), fitz.Point(start_x + table_w, mid_y))

    cx = start_x
    for cw in col_widths[:-1]:
        cx += cw
        shape.draw_line(fitz.Point(cx, start_y), fitz.Point(cx, start_y + table_h))

    shape.finish(color=_RED, width=border_w)
    shape.commit()

    headers = ["全宗号", "门类·年度", "保管期限", "件号", "页数"]
    values = [
        parsed.get("fonds_code", ""),
        parsed.get("category_year", ""),
        parsed.get("retention", ""),
        parsed.get("item_no", ""),
        str(page_count) if page_count else "",
    ]

    tw_header = fitz.TextWriter(page.rect)
    tw_data = fitz.TextWriter(page.rect)

    cx = start_x
    for i, (header, value) in enumerate(zip(headers, values)):
        cw = col_widths[i]
        _insert_centered_text(tw_header, font, header_fs, header, cx, start_y, cw, row_h)
        _insert_centered_text(tw_data, font, data_fs, value, cx, mid_y, cw, row_h)
        cx += cw

    tw_header.write_text(page, color=_RED)
    tw_data.write_text(page, color=_RED)

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def _insert_centered_text(
    tw: fitz.TextWriter,
    font: fitz.Font,
    fontsize: float,
    text: str,
    cell_x: float,
    cell_y: float,
    cell_w: float,
    cell_h: float,
) -> None:
    """在单元格内水平+垂直居中插入文本。"""
    if not text:
        return
    text_w = font.text_length(text, fontsize=fontsize)
    ascender = fontsize * font.ascender
    descender = fontsize * abs(font.descender)
    text_h = ascender + descender

    x = cell_x + (cell_w - text_w) / 2
    y = cell_y + (cell_h - text_h) / 2 + ascender

    try:
        tw.append(fitz.Point(x, y), text, font=font, fontsize=fontsize)
    except Exception:
        pass


def _page_has_existing_stamp(page: fitz.Page) -> bool:
    """检测页面顶部是否已有手工红色归档章。

    策略：将页面顶部 15% 区域渲染为低分辨率位图，
    统计红色像素（R>150, G<100, B<100）占比，
    超过阈值则判定存在手工归档章。
    """
    try:
        pw, ph = page.rect.width, page.rect.height
        clip = fitz.Rect(0, 0, pw, ph * 0.15)
        # 低分辨率渲染以提高速度（72 * 0.5 = 36 dpi 即可）
        mat = fitz.Matrix(0.5, 0.5)
        pix = page.get_pixmap(matrix=mat, clip=clip, alpha=False)
        samples = pix.samples  # bytes: R G B R G B ...
        total_pixels = pix.width * pix.height
        if total_pixels == 0:
            return False
        red_count = 0
        for i in range(0, len(samples), 3):
            r, g, b = samples[i], samples[i + 1], samples[i + 2]
            if r > 150 and g < 100 and b < 100:
                red_count += 1
        ratio = red_count / total_pixels
        logger.debug("stamp detection: red_ratio=%.4f (%d/%d)", ratio, red_count, total_pixels)
        return ratio > 0.005  # 0.5% 以上红色像素视为有手工章
    except Exception:
        logger.debug("stamp detection failed, assuming no existing stamp", exc_info=True)
        return False


def _draw_stamp_on_page(
    page: fitz.Page,
    parsed: dict[str, str],
    page_count: int,
) -> None:
    """在已有页面的顶部居中位置绘制归档章表格（叠加，不新增页面）。

    所有尺寸按页面宽度相对于 A4 标准宽度等比缩放。
    """
    font = fitz.Font("china-s")
    pw = page.rect.width
    s = _scale_for_page(pw)

    col_widths = [w * s for w in _BASE_COL_WIDTHS]
    row_h = _BASE_ROW_HEIGHT * s
    header_fs = _BASE_HEADER_FONT_SIZE * s
    data_fs = _BASE_DATA_FONT_SIZE * s
    border_w = _BASE_BORDER_WIDTH * s

    table_w = sum(col_widths)
    start_x = (pw - table_w) / 2
    start_y = 12 * s

    # 绘制白色背景（遮盖底层内容）
    bg_rect = fitz.Rect(
        start_x - 4 * s, start_y - 4 * s,
        start_x + table_w + 4 * s, start_y + row_h * 2 + 4 * s,
    )
    shape = page.new_shape()
    shape.draw_rect(bg_rect)
    shape.finish(color=None, fill=(1, 1, 1))  # white fill, no border
    shape.commit()

    # 绘制表格边框
    table_h = row_h * 2
    shape2 = page.new_shape()

    outer = fitz.Rect(start_x, start_y, start_x + table_w, start_y + table_h)
    shape2.draw_rect(outer)

    mid_y = start_y + row_h
    shape2.draw_line(fitz.Point(start_x, mid_y), fitz.Point(start_x + table_w, mid_y))

    cx = start_x
    for cw in col_widths[:-1]:
        cx += cw
        shape2.draw_line(fitz.Point(cx, start_y), fitz.Point(cx, start_y + table_h))

    shape2.finish(color=_RED, width=border_w)
    shape2.commit()

    # 填写文字
    headers = ["全宗号", "门类·年度", "保管期限", "件号", "页数"]
    values = [
        parsed.get("fonds_code", ""),
        parsed.get("category_year", ""),
        parsed.get("retention", ""),
        parsed.get("item_no", ""),
        str(page_count) if page_count else "",
    ]

    tw_header = fitz.TextWriter(page.rect)
    tw_data = fitz.TextWriter(page.rect)

    cx = start_x
    for i, (header, value) in enumerate(zip(headers, values)):
        cw = col_widths[i]
        _insert_centered_text(tw_header, font, header_fs, header, cx, start_y, cw, row_h)
        _insert_centered_text(tw_data, font, data_fs, value, cx, mid_y, cw, row_h)
        cx += cw

    tw_header.write_text(page, color=_RED)
    tw_data.write_text(page, color=_RED)


def overlay_stamp_on_first_page(pdf_bytes: bytes, archive_no: str, page_count: int) -> bytes:
    """在 PDF 第一页顶部叠加归档章，返回修改后的 PDF bytes。

    如果首页顶部已检测到手工红色归档章，则跳过叠加，原样返回。
    """
    parsed = parse_archive_no_for_stamp(archive_no)
    if not parsed:
        return pdf_bytes  # 无法解析，原样返回

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    if doc.page_count == 0:
        doc.close()
        return pdf_bytes

    first_page = doc[0]

    # 检测是否已有手工归档章
    if _page_has_existing_stamp(first_page):
        logger.info("首页已检测到手工归档章，跳过数字章叠加 (archive_no=%s)", archive_no)
        doc.close()
        return pdf_bytes

    _draw_stamp_on_page(first_page, parsed, page_count)

    result = doc.tobytes()
    doc.close()
    return result
