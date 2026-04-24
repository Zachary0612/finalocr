from app.domains.quality.quality_service import compute_metadata_confidence


def test_compute_metadata_confidence_requires_archive_no_and_responsible_party():
    docs = [
        {
            "metadata_json": {
                "title": "关于开展安全生产检查的通知",
                "date": "20240524",
                "archive_no": "",
                "responsible_party": "重庆两江新区文化传媒集团有限公司",
                "doc_no": "渝文〔2024〕3号",
            }
        }
    ]

    assert compute_metadata_confidence(docs) == 0.0


def test_compute_metadata_confidence_does_not_require_doc_no():
    docs = [
        {
            "metadata_json": {
                "title": "2024年5月安全生产工作会议纪要",
                "date": "20240524",
                "archive_no": "WS·2024·D30-0156",
                "responsible_party": "重庆两江新区文化传媒集团有限公司",
                "doc_no": "",
            }
        }
    ]

    assert compute_metadata_confidence(docs) == 1.0


def test_compute_metadata_confidence_tracks_completion_ratio():
    docs = [
        {
            "metadata_json": {
                "title": "通知一",
                "date": "20240524",
                "archive_no": "WS·2024·D30-0156",
                "responsible_party": "重庆两江新区文化传媒集团有限公司",
            }
        },
        {
            "metadata_json": {
                "title": "通知二",
                "date": "20240525",
                "archive_no": "",
                "responsible_party": "",
            }
        },
    ]

    assert compute_metadata_confidence(docs) == 0.5
