from app.extract_fields import extract_fields


def test_extract_fields_leaves_title_empty_when_only_body_lines_exist():
    full_text = "\n".join(
        [
            "2024年5月24日，重庆两江新区文化传媒集团有限公司召开安全生产工作会议。",
            "会议纪要如下：一是强化责任落实，二是完善风险排查，三是做好整改闭环。",
            "参会人员围绕生产经营、安全管理、应急处置等事项进行了充分讨论。",
        ]
    )

    fields = extract_fields("WS.2024.D30.001.jpg", full_text, [], 1)

    assert fields["题名"] == ""


def test_extract_fields_prefers_structured_title_region():
    result_json = [
        {
            "regions": [
                {"type": "text", "content": "正文内容"},
                {"type": "doc_title", "content": "关于开展安全生产检查的通知"},
            ]
        }
    ]

    fields = extract_fields("WS.2024.D30.001.jpg", "正文内容", result_json, 1)

    assert fields["题名"] == "关于开展安全生产检查的通知"


def test_extract_fields_accepts_standard_title_line():
    full_text = "\n".join(
        [
            "重庆两江新区文化传媒集团有限公司",
            "关于开展安全生产检查的通知",
            "各部门请按照要求执行。",
        ]
    )

    fields = extract_fields("WS.2024.D30.001.jpg", full_text, [], 1)

    assert fields["题名"] == "关于开展安全生产检查的通知"


def test_extract_fields_rejects_longest_body_line_as_title():
    full_text = "\n".join(
        [
            "001",
            "2024年第13期",
            "本次会议围绕安全生产、项目建设、资金管理、风险防控、人员培训等内容进行讨论，形成以下会议纪要。",
            "重庆两江新区文化传媒集团有限公司",
        ]
    )

    fields = extract_fields("WS.2024.D30.001.jpg", full_text, [], 1)

    assert fields["题名"] == ""


def test_extract_fields_derives_archive_number_and_storage_path_from_folder():
    fields = extract_fields(
        "scan-001.jpg",
        "",
        [],
        1,
        file_path=r"D:\archive\WS\2024\D30\156\scan-001.jpg",
    )

    assert fields["档号"] == "WS·2024·D30-156"
    assert fields["存放路径"] == "/WS/2024/D30/0156"


def test_extract_fields_strips_page_suffix_from_page_image_archive_no():
    fields = extract_fields(
        "WS.2024.D10-0311-001.jpg",
        "",
        [],
        1,
    )

    assert fields["档号"] == "WS·2024·D10-0311"
    assert fields["存放路径"] == "/WS/2024/D10/0311"


def test_extract_fields_extracts_period_style_doc_no():
    fields = extract_fields(
        "WS.2024.D30-0156.jpg",
        "重庆两江新区文化传媒集团有限公司\n2024年第13期\n关于开展安全生产检查的通知",
        [],
        1,
    )

    assert fields["文号"] == "2024年第13期"


def test_extract_fields_extracts_responsible_from_footer_issue_line():
    result_json = [
        {
            "lines": [
                {"text": "关于开展安全生产检查的通知", "bbox": [100, 100, 600, 130]},
                {"text": "重庆两江新区文化传媒集团有限公司", "bbox": [80, 900, 360, 920]},
                {"text": "2024年5月24日印发", "bbox": [390, 900, 560, 920]},
            ],
            "regions": [],
        }
    ]

    fields = extract_fields(
        "WS.2024.D30-0156.jpg",
        "关于开展安全生产检查的通知\n重庆两江新区文化传媒集团有限公司\n2024年5月24日印发",
        result_json,
        1,
    )

    assert fields["责任者"] == "重庆两江新区文化传媒集团有限公司"


def test_extract_fields_reads_merged_table_label_value_cells():
    result_json = [
        {
            "regions": [
                {
                    "type": "table",
                    "table_data": [
                        ["题名关于开展安全生产检查的通知", "文号渝文〔2024〕13号"],
                        ["责任者", "重庆两江新区文化传媒集团有限公司", "密级", "内部"],
                    ],
                }
            ]
        }
    ]

    fields = extract_fields("scan.jpg", "", result_json, 1)

    assert fields["题名"] == "关于开展安全生产检查的通知"
    assert fields["文号"] == "渝文〔2024〕13号"
    assert fields["责任者"] == "重庆两江新区文化传媒集团有限公司"
    assert fields["密级"] == "内部"
