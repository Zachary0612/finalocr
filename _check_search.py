import asyncio, sys, json
sys.path.insert(0, '.')
from app.db.database import async_session
from app.db.models import OCRTask, PageRecord, ArchiveRecord
from sqlalchemy import select, distinct, or_, cast, String as SAString, func as sa_func
from sqlalchemy import desc, text as sa_text

def _cut_around(text, keyword, context=50):
    idx = text.lower().find(keyword.lower())
    if idx < 0:
        return text[:context * 2] if text else ""
    start = max(0, idx - context)
    end = min(len(text), idx + len(keyword) + context)
    snippet = text[start:end].replace("\n", " ")
    return ("..." if start > 0 else "") + snippet + ("..." if end < len(text) else "")

def _build_snippet_from_task(task, keyword):
    lowered = keyword.lower()
    if task.full_text and lowered in task.full_text.lower():
        return _cut_around(task.full_text, keyword)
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
    if lowered in (task.filename or "").lower():
        return f"文件名匹配：{task.filename}"
    return ""

async def check_match_pages():
    """Check which page_index the keyword appears on for each batch"""
    async with async_session() as db:
        rows = (await db.execute(sa_text(
            "SELECT DISTINCT batch_id, page_index FROM page_records WHERE ocr_text ILIKE :kw ORDER BY batch_id, page_index"
        ), {"kw": "%罗杰%"})).fetchall()
        print("=== PageRecord matches by batch + page ===")
        for r in rows:
            print(f"  batch={r[0]!r} page_index={r[1]}")
        print(f"\nTotal: {len(rows)} rows")

asyncio.run(check_match_pages())
sys.exit(0)

async def simulate():
    q = "罗杰"
    keyword = f"%{q}%"

    async with async_session() as db:
        task_condition = or_(
            OCRTask.filename.ilike(keyword),
            OCRTask.full_text.ilike(keyword),
            cast(OCRTask.result_json, SAString).ilike(keyword),
        )

        # Step 1: task batch_ids
        task_stmt = select(distinct(OCRTask.batch_id)).where(task_condition, OCRTask.batch_id.isnot(None))
        task_batch_ids = set((await db.execute(task_stmt)).scalars().all()) - {None, ""}
        print(f"task_batch_ids: {task_batch_ids}")

        # Step 1b: task ids
        task_id_stmt = select(distinct(OCRTask.id)).where(task_condition)
        content_task_ids = set((await db.execute(task_id_stmt)).scalars().all())
        print(f"content_task_ids: {content_task_ids}")

        # Step 2: page batch_ids
        page_stmt = select(distinct(PageRecord.batch_id)).where(PageRecord.ocr_text.ilike(keyword))
        page_batch_ids = set((await db.execute(page_stmt)).scalars().all()) - {None, ""}
        print(f"page_batch_ids ({len(page_batch_ids)}): {page_batch_ids}")

        # Step 3: meta batch_ids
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
        meta_batch_ids = set((await db.execute(meta_stmt)).scalars().all()) - {None, ""}

        # Step 4: extra via task_id
        extra_batch_ids = set()
        if content_task_ids:
            extra_stmt = (
                select(distinct(ArchiveRecord.batch_id))
                .where(ArchiveRecord.task_id.in_(content_task_ids), ArchiveRecord.batch_id.isnot(None))
            )
            extra_batch_ids = set((await db.execute(extra_stmt)).scalars().all()) - {None, ""}

        content_batch_ids = task_batch_ids | page_batch_ids | extra_batch_ids
        all_batch_ids = content_batch_ids | meta_batch_ids
        print(f"all_batch_ids ({len(all_batch_ids)}): {all_batch_ids}")

        if not all_batch_ids:
            print("NO RESULTS")
            return

        # Step 5: get records
        ar_stmt = select(ArchiveRecord).where(ArchiveRecord.batch_id.in_(all_batch_ids))
        ar_stmt = ar_stmt.order_by(desc(ArchiveRecord.created_at))
        ar_stmt = ar_stmt.limit(20)
        records = (await db.execute(ar_stmt)).scalars().all()
        print(f"\nFound {len(records)} ArchiveRecords")

        # Step 6: batch pre-fetch
        needed_batch_ids = {r.batch_id for r in records if r.batch_id in content_batch_ids}
        needed_task_ids = {r.task_id for r in records if r.task_id and r.task_id in content_task_ids}
        print(f"needed_task_ids: {needed_task_ids}")

        snippet_tasks = {}
        if needed_task_ids:
            rows_t = (await db.execute(select(OCRTask).where(OCRTask.id.in_(needed_task_ids)))).scalars().all()
            snippet_tasks = {t.id: t for t in rows_t}
            print(f"snippet_tasks loaded: {list(snippet_tasks.keys())}")

        batch_task_map = {}
        unfetched_batches = (needed_batch_ids & task_batch_ids) - {t.batch_id for t in snippet_tasks.values() if t.batch_id}
        print(f"unfetched_batches: {unfetched_batches}")
        if unfetched_batches:
            rows_bt = (await db.execute(
                select(OCRTask).where(OCRTask.batch_id.in_(unfetched_batches), task_condition)
            )).scalars().all()
            for t in rows_bt:
                if t.batch_id and t.batch_id not in batch_task_map:
                    batch_task_map[t.batch_id] = t
            print(f"batch_task_map loaded: {list(batch_task_map.keys())}")

        # Step 7: Generate snippets
        print("\n=== SNIPPET GENERATION ===")
        for r in records:
            snippet = ""
            match_source = "metadata"

            if r.batch_id in content_batch_ids:
                match_source = "content"

                task_for_snippet = snippet_tasks.get(r.task_id) if r.task_id else None
                if not task_for_snippet and r.batch_id:
                    task_for_snippet = batch_task_map.get(r.batch_id)

                if task_for_snippet:
                    snippet = _build_snippet_from_task(task_for_snippet, q)
                    if snippet:
                        match_source = f"content(task={task_for_snippet.id})"

                if not snippet and r.batch_id in page_batch_ids:
                    snippet_row = (await db.execute(
                        select(PageRecord.ocr_text)
                        .where(PageRecord.batch_id == r.batch_id, PageRecord.ocr_text.ilike(keyword))
                        .order_by(PageRecord.page_index.asc())
                        .limit(1)
                    )).scalar()
                    if snippet_row:
                        snippet = _cut_around(snippet_row, q)
                        match_source = "content(page_record)"

            has_keyword = "罗杰" in snippet if snippet else False
            print(f"AR {r.id} [{match_source}] has_kw={has_keyword} snippet={snippet[:80]!r}{'...' if len(snippet)>80 else ''}")

asyncio.run(simulate())
