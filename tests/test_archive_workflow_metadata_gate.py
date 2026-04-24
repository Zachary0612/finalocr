import unittest
from unittest.mock import AsyncMock, patch

from app.domains.document_splitting.splitting_service import split_into_draft_docs, to_doc_schema
from app.services import archive_workflow as workflow_service


class DocumentSplittingSourceFieldTests(unittest.TestCase):
    def test_split_into_draft_docs_populates_archive_source_fields_from_image_uri(self):
        pages = [
            {
                "page_id": "page-1",
                "page_index": 0,
                "image_uri": r"D:\archive\WS\2024\D30\0156\sf_demo_001.jpg",
                "first_page_score": 0.8,
                "duplicate_score": 0.0,
                "candidates": {},
                "page_relation_json": {},
            }
        ]

        docs = split_into_draft_docs(pages, [], "batch-a")

        self.assertEqual(len(docs), 1)
        self.assertEqual(docs[0].archive_no, "WS·2024·D30-0156")
        self.assertEqual(docs[0].storage_path, "/WS/2024/D30/0156")
        self.assertEqual(docs[0].filename, "sf_demo_001.jpg")
        self.assertEqual(docs[0].file_path, r"D:\archive\WS\2024\D30\0156\sf_demo_001.jpg")

        payload = to_doc_schema(docs[0])
        self.assertEqual(payload["archive_no"], "WS·2024·D30-0156")
        self.assertEqual(payload["storage_path"], "/WS/2024/D30/0156")
        self.assertEqual(payload["filename"], "sf_demo_001.jpg")
        self.assertEqual(payload["file_path"], r"D:\archive\WS\2024\D30\0156\sf_demo_001.jpg")


class ArchiveWorkflowMetadataGateTests(unittest.IsolatedAsyncioTestCase):
    async def test_run_draft_subgraph_blocks_when_archive_no_or_responsible_missing(self):
        state = {
            "task_id": "wf_batch_a",
            "batch_id": "batch-a",
            "tenant_id": "tenant-a",
            "draft_docs": [
                {
                    "tmp_doc_id": "doc-1",
                    "page_ids": ["page-1"],
                    "status": "draft",
                    "confidence": 0.82,
                    "start_page": 0,
                    "end_page": 0,
                }
            ],
            "pages": [{"page_id": "page-1", "ocr_text": "正文"}],
            "blocked_reasons": [],
            "artifacts": {},
            "metrics": {},
            "policy_rules": {},
            "checkpoints": {},
        }

        with patch(
            "app.domains.draft_pipeline.draft_service.extract_draft_metadata",
            return_value={
                "title": "关于开展安全生产检查的通知",
                "date": "20240524",
                "doc_no": "渝文〔2024〕3号",
                "page_count": 1,
                "preservation_period": "10y",
                "responsible_party": "",
                "archive_no": "",
                "storage_path": "",
            },
        ), patch(
            "app.domains.draft_pipeline.draft_service.generate_draft_tags",
            return_value=[],
        ), patch(
            "app.domains.quality.quality_service.compute_quality_scores",
            return_value={"final_readiness_score": 0.95},
        ), patch(
            "app.domains.quality.quality_service.is_ready_for_final",
            return_value=True,
        ), patch(
            "app.domains.draft_pipeline.draft_service.persist_draft_docs",
            new=AsyncMock(return_value=["doc-1"]),
        ), patch(
            "app.domains.draft_pipeline.draft_service.register_artifact",
            new=AsyncMock(return_value="art-1"),
        ), patch(
            "app.domains.draft_pipeline.draft_service.upload_draft_catalog",
            new=AsyncMock(return_value="tenant/default/batch/batch-a/draft/catalog_v1.json"),
        ), patch(
            "app.services.export_service.export_searchable_pdf",
            new=AsyncMock(return_value="tenant/default/batch/batch-a/draft/searchable_v1.pdf"),
        ), patch(
            "app.infrastructure.callback.workflow_events.emit_node_completed",
            new=AsyncMock(),
        ):
            result = await workflow_service.node_run_draft_subgraph(state)

        self.assertIn("metadata_gate_failed", " ".join(result["blocked_reasons"]))
        self.assertEqual(result["draft_docs"][0]["status"], "review_required")
        self.assertEqual(result["draft_docs"][0]["boundary_reason"], "metadata_quality_insufficient")

    async def test_create_review_tasks_marks_archive_no_and_responsible_as_missing(self):
        create_tasks = AsyncMock(return_value=["rt-1"])
        state = {
            "task_id": "wf_batch_a",
            "batch_id": "batch-a",
            "tenant_id": "tenant-a",
            "draft_docs": [
                {
                    "tmp_doc_id": "doc-1",
                    "page_ids": ["page-1"],
                    "status": "draft",
                    "confidence": 0.82,
                    "metadata_json": {
                        "title": "关于开展安全生产检查的通知",
                        "date": "20240524",
                        "doc_no": "渝文〔2024〕3号",
                        "archive_no": "",
                        "responsible_party": "",
                    },
                }
            ],
            "blocked_reasons": ["metadata_gate_failed: missing_required_fields=1"],
        }

        with patch(
            "app.domains.review.review_service.create_review_tasks",
            new=create_tasks,
        ):
            result = await workflow_service.node_create_review_tasks(state)

        self.assertEqual(result["review_tasks"], ["rt-1"])
        task_specs = create_tasks.await_args.kwargs["task_specs"]
        metadata_specs = [spec for spec in task_specs if spec["task_type"] == "metadata"]
        self.assertEqual(len(metadata_specs), 1)
        missing_fields = metadata_specs[0]["evidence"]["missing_fields"]
        self.assertIn("archive_no", missing_fields)
        self.assertIn("responsible_party", missing_fields)

