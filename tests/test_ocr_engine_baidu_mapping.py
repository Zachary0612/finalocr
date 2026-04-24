import unittest
from unittest.mock import patch

from app.core.ocr_engine import _map_baidu_page


class _FakeImage:
    shape = (1000, 800, 3)


class BaiduPageMappingTests(unittest.TestCase):
    def test_map_page_handles_nested_polygon_locations(self):
        page = {
            "layouts": [
                {
                    "layout_id": "layout-1",
                    "type": "text",
                    "position": [[[10, 20], [110, 20], [110, 60], [10, 60]]],
                    "text": "测试文本",
                    "span_boxes": [
                        {
                            "text": "测试片段",
                            "location": [[[12, 22], [50, 22], [50, 36], [12, 36]]],
                        }
                    ],
                }
            ],
            "tables": [],
            "images": [],
        }

        mapped = _map_baidu_page(page)
        self.assertEqual(len(mapped["regions"]), 1)
        region = mapped["regions"][0]
        self.assertEqual(region["bbox"], [10.0, 20.0, 110.0, 60.0])
        self.assertEqual(region["region_lines"][0]["bbox"], [12.0, 22.0, 50.0, 36.0])

    def test_map_page_handles_invalid_span_location_without_crash(self):
        page = {
            "layouts": [
                {
                    "layout_id": "layout-2",
                    "type": "text",
                    "position": [0, 0, 100, 40],
                    "text": "示例",
                    "span_boxes": [
                        {"text": "片段A", "location": [10, 10, 30, 15]},
                        {"text": "片段B", "location": [[["bad"]]]},
                    ],
                }
            ],
            "tables": [],
            "images": [],
        }

        mapped = _map_baidu_page(page)
        self.assertEqual(len(mapped["regions"]), 1)
        region_lines = mapped["regions"][0]["region_lines"]
        self.assertEqual(len(region_lines), 2)
        self.assertEqual(region_lines[0]["bbox"], [10.0, 10.0, 40.0, 25.0])
        self.assertEqual(region_lines[1]["bbox"], [])

    def test_map_page_promotes_empty_visual_title_region(self):
        page = {
            "layouts": [
                {
                    "layout_id": "image-title",
                    "type": "image",
                    "position": [100, 80, 400, 90],
                    "text": "",
                    "span_boxes": [],
                }
            ],
            "tables": [],
            "images": [{"layout_id": "image-title"}],
        }

        with (
            patch("app.core.ocr_engine._require_cv_stack", return_value=None),
            patch("app.core.ocr_engine._cv_imread", return_value=_FakeImage()),
            patch(
                "app.core.ocr_engine._extract_visual_title_from_crop",
                return_value={
                    "content": "会议纪要",
                    "region_lines": [
                        {
                            "line_num": 1,
                            "text": "会议纪要",
                            "confidence": 0.98,
                            "bbox": [[120, 95], [480, 95], [480, 155], [120, 155]],
                        }
                    ],
                },
            ) as crop_ocr,
        ):
            mapped = _map_baidu_page(page, image_path="demo.png")

        self.assertEqual(len(mapped["regions"]), 1)
        region = mapped["regions"][0]
        self.assertEqual(region["type"], "title")
        self.assertEqual(region["content"], "会议纪要")
        self.assertEqual(region["region_lines"][0]["text"], "会议纪要")
        crop_ocr.assert_called_once()

    def test_map_page_infers_visual_title_from_doc_title_context(self):
        page = {
            "layouts": [
                {
                    "layout_id": "image-title",
                    "type": "image",
                    "position": [100, 80, 400, 90],
                    "text": "",
                    "span_boxes": [],
                },
                {
                    "layout_id": "doc-title",
                    "type": "doc_title",
                    "position": [120, 300, 420, 80],
                    "text": "2024年5月安全生产工作会议纪要",
                    "span_boxes": [],
                },
            ],
            "tables": [],
            "images": [{"layout_id": "image-title"}],
        }

        with (
            patch("app.core.ocr_engine._require_cv_stack", return_value=None),
            patch("app.core.ocr_engine._cv_imread", return_value=_FakeImage()),
            patch("app.core.ocr_engine._extract_visual_title_from_crop", return_value=None),
        ):
            mapped = _map_baidu_page(page, image_path="demo.png")

        self.assertEqual(mapped["regions"][0]["type"], "title")
        self.assertEqual(mapped["regions"][0]["content"], "会议纪要")
        self.assertEqual(mapped["regions"][1]["type"], "doc_title")


if __name__ == "__main__":
    unittest.main()
