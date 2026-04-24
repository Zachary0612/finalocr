from __future__ import annotations

import argparse
import asyncio
import logging

from sqlalchemy import select

from app.db.database import async_session
from app.db.models import OCRTask
from app.services.batch_merge_extraction_service import batch_merge_extract_fields

logger = logging.getLogger("backfill_archive_records")


async def _resolve_batch_ids(batch_id: str | None) -> list[str]:
    if batch_id:
        return [batch_id]
    async with async_session() as db:
        rows = await db.execute(
            select(OCRTask.batch_id)
            .where(OCRTask.batch_id.is_not(None))
            .where(OCRTask.batch_id != "")
            .distinct()
            .order_by(OCRTask.batch_id.asc())
        )
        return [row[0] for row in rows.all() if row[0]]


async def _run(batch_id: str | None, limit: int | None) -> int:
    batch_ids = await _resolve_batch_ids(batch_id)
    if limit is not None and limit > 0:
        batch_ids = batch_ids[:limit]
    if not batch_ids:
        logger.info("No batches found for backfill.")
        return 0

    updated = 0
    for current_batch_id in batch_ids:
        async with async_session() as db:
            logger.info("Backfilling archive metadata for batch %s", current_batch_id)
            payload = await batch_merge_extract_fields(
                db,
                batch_id=current_batch_id,
                include_evidence=False,
            )
            if payload:
                updated += 1
    return updated


def main() -> None:
    parser = argparse.ArgumentParser(description="Backfill archive search metadata into Java archive_records.")
    parser.add_argument("--batch-id", help="Only backfill a single batch id.")
    parser.add_argument("--limit", type=int, help="Only process the first N batches.")
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging verbosity.",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )
    updated = asyncio.run(_run(args.batch_id, args.limit))
    logger.info("Backfill finished. processed_batches=%d", updated)


if __name__ == "__main__":
    main()
