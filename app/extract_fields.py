"""
从数据库中提取已识别文档的关键字段，写入归档文件目录 Excel
字段：档号、文号、责任者、题名、日期、页数、密级、存放路径、备注
"""
import asyncio
from pathlib import Path

import openpyxl
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.services.excel_export import extract_fields as _rich_extract_fields

# ===== 配置 =====
import os as _os
DATABASE_URL = _os.getenv("DATABASE_URL", "postgresql+asyncpg://postgres:123456@localhost:5432/ocr_db")
# 模版文件所在文件夹（用于按 file_path 模糊匹配数据库任务）
TEMPLATE_FOLDER = _os.getenv("TEMPLATE_FOLDER", r"D:\GOOLGE\软件著录\模版文件")
# 写入目标 Excel（xls 格式，使用 openpyxl 会生成新文件覆盖）
OUTPUT_XLSX = _os.getenv("OUTPUT_XLSX", r"D:\GOOLGE\软件著录\归档文件目录（所需字段）.xls")


def extract_fields(filename: str, full_text: str, result_json, page_count: int, *, file_path: str = "") -> dict:
    """从 OCR 结果中提取关键字段。

    当前项目的富规则实现已经沉淀在 app.services.excel_export 中，这里作为
    历史入口兼容层，避免字段提取逻辑分叉。
    """
    return _rich_extract_fields(
        filename,
        full_text,
        result_json,
        page_count,
        file_path=file_path,
    )

async def main():
    print("正在连接数据库...")
    engine = create_async_engine(DATABASE_URL)

    # 将 Windows 路径转为 SQL LIKE 模式（转义反斜线）
    folder_like = TEMPLATE_FOLDER.replace("\\", "\\\\") + "%"
    print(f"查询路径模式: {folder_like}")

    async with engine.begin() as conn:
        result = await conn.execute(text(
            "SELECT id, filename, mode, status, page_count, full_text, result_json, file_path "
            "FROM ocr_tasks "
            "WHERE file_path LIKE :pattern AND status = 'done' "
            "ORDER BY filename"
        ), {"pattern": folder_like})
        rows = result.fetchall()

        # 如果按路径查不到，则按最近任务查询（兜底）
        if not rows:
            print("按路径未匹配，尝试查询最近100条已完成任务...")
            result2 = await conn.execute(text(
                "SELECT id, filename, mode, status, page_count, full_text, result_json, file_path "
                "FROM ocr_tasks WHERE status = 'done' ORDER BY id DESC LIMIT 100"
            ))
            rows = result2.fetchall()

    await engine.dispose()

    print(f"共找到 {len(rows)} 条已识别任务（含重复）")
    if not rows:
        print("未找到任何已完成的任务，请先进行批量识别。")
        return

    # 按文件名去重，保留 id 最大（最新）的一条
    seen = {}
    for row in rows:
        task_id, filename, mode, status, page_count, full_text, result_json, file_path = row
        fname_key = Path(filename).name
        if fname_key not in seen or task_id > seen[fname_key][0]:
            seen[fname_key] = (task_id, filename, mode, status, page_count, full_text, result_json, file_path)

    deduped = sorted(seen.values(), key=lambda r: r[1])  # 按文件名排序
    print(f"去重后共 {len(deduped)} 条不同文件")

    # 提取字段
    headers = ['档号', '文号', '责任者', '题名', '日期', '页数', '密级', '存放路径', '备注']
    records = []
    for row in deduped:
        task_id, filename, mode, status, page_count, full_text, result_json, file_path = row
        fields = extract_fields(filename, full_text or "", result_json, page_count, file_path=file_path or "")
        records.append(fields)
        title_preview = fields['题名'][:30] if fields['题名'] else '（未提取到）'
        print(f"  [{task_id}] {filename}: 题名={title_preview}...")

    # 写入 Excel（openpyxl，保存为 .xls 同名文件但实际是 xlsx 格式）
    out_path = Path(OUTPUT_XLSX)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "归档文件目录"

    # 标题行
    ws.merge_cells('A1:I1')
    ws['A1'] = '归档文件目录'
    ws['A1'].font = openpyxl.styles.Font(size=14, bold=True)
    ws['A1'].alignment = openpyxl.styles.Alignment(horizontal='center')

    # 表头
    for col_idx, header in enumerate(headers, 1):
        cell = ws.cell(row=2, column=col_idx, value=header)
        cell.font = openpyxl.styles.Font(bold=True)
        cell.alignment = openpyxl.styles.Alignment(horizontal='center')

    # 数据行
    for row_idx, record in enumerate(records, 3):
        for col_idx, key in enumerate(headers, 1):
            ws.cell(row=row_idx, column=col_idx, value=record.get(key, ""))

    # 列宽
    col_widths = {'A': 20, 'B': 25, 'C': 15, 'D': 50, 'E': 12, 'F': 6, 'G': 8, 'H': 24, 'I': 15}
    for col, width in col_widths.items():
        ws.column_dimensions[col].width = width

    # 保存（openpyxl 保存 .xls 扩展名，Excel 可直接打开）
    wb.save(str(out_path))
    print(f"\n已保存到: {out_path}")
    print(f"共写入 {len(records)} 条记录")
    print("\n注意：openpyxl 生成的是 xlsx 格式，文件扩展名为 .xls 但 Excel 可正常打开。")


if __name__ == "__main__":
    asyncio.run(main())
