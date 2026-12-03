from __future__ import annotations

import re
from io import BytesIO
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest
from reportlab.pdfbase import pdfmetrics

from slim_report_core import Report, ReportValidationError, render_html, render_pdf
from slim_report_core.rendering.context import create_render_context
from slim_report_core.rendering.pagination import build_render_pages, pagination_summary
from slim_report_core.rendering.text_layout import measure_text
from slim_report_core.serialization import JSONSerializer
from slim_rpt_01_fixture import LAB_NAME, REMARK, TOKEN, laboratory_data, laboratory_template


def load(payload: dict[str, Any]) -> Report:
    return JSONSerializer().load_mapping(payload)


def pdf_pages(report: Report, data: dict[str, Any]) -> list[Any]:
    pypdf = pytest.importorskip("pypdf")
    return list(pypdf.PdfReader(BytesIO(render_pdf(report, data))).pages)


def test_wrap_uses_exact_font_width_and_preserves_every_character() -> None:
    width = pdfmetrics.stringWidth("Wide text ", "Courier-BoldOblique", 11)
    value = "Wide text wider\r\n\r\n" + TOKEN
    layout = measure_text("example", value, width, "Courier-BoldOblique", 11, spacing=1.6)
    lines = layout.lines
    assert [line.text for line in lines[:3]] == ["Wide text ", "wider", ""]
    assert "".join(line.text for line in lines[3:]) == TOKEN
    assert layout.leading == pytest.approx(17.6)
    for line in lines:
        assert line.width <= width + 1e-6
        assert line.width == pytest.approx(pdfmetrics.stringWidth(line.text, layout.font, 11))


def test_report_pdf_contains_full_result_text_in_order() -> None:
    report = load(laboratory_template())
    data = laboratory_data(4)
    pages = pdf_pages(report, data)
    assert len(pages) == 1
    assert tuple(pages[0].mediabox)[2:] == (612, 792)
    text = pages[0].extract_text()
    flat = " ".join(text.split())
    assert LAB_NAME in flat
    assert "LAB-01 0 M01" in flat
    assert "LAB-02 R02" in flat and "M02" not in flat
    assert TOKEN in "".join(text.split())
    assert f"R04 START. {REMARK} R04 END." in flat
    assert "M04 line one < A & B >. Follow-up: 12 \u00b5mol/L. M04 END." in flat
    assert "Page 1 of 1" in text and "Synthetic laboratory reviewer" in text


def test_dynamic_rows_and_following_objects_preserve_their_spacing() -> None:
    report = load(laboratory_template())
    plans = build_render_pages(create_render_context(report, laboratory_data(4)))
    objects = {obj.id: obj for obj, _ in plans[0].objects}
    result = objects["result_value__row_2"]
    following = objects["row_status__row_2"]
    next_row = objects["result_value__row_3"]
    assert result.height > 60
    assert following.y == pytest.approx(result.y + result.height + 3)
    assert next_row.y > following.y + following.height
    assert result.x == next_row.x
    assert objects["test_id__row_2"].y == pytest.approx(result.y + 1)


def test_grouped_landscape_keeps_headings_and_signatories_on_each_page() -> None:
    report = load(laboratory_template(grouped=True))
    data = laboratory_data(18)
    pages = pdf_pages(report, data)
    assert len(pages) == 9
    extracted = [page.extract_text() for page in pages]
    full_text = " ".join(extracted)
    assert re.findall(r"\bLAB-\d+\b", full_text) == [f"LAB-{i:02d}" for i in range(1, 19)]
    assert "Hematology total: 9" in full_text
    assert "Chemistry total: 9" in full_text
    expected_headings = ["Test", "Result", "Remarks"]
    column_x = [27.0, 126.0, 322.5]
    heading_y = 235.6875
    for index, (page, text) in enumerate(zip(pages, extracted, strict=True), 1):
        assert tuple(page.mediabox)[2:] == (540, 337.5)
        normalized = " ".join(text.split())
        assert LAB_NAME in normalized
        assert "LABORATORY RESULTS / TRAINING SAMPLE Test Result Remarks" in normalized
        assert f"Page {index} of 9" in normalized
        assert "Reviewed by: Synthetic laboratory reviewer" in normalized

        # Read the PDF text origins before the extractor groups adjacent strings.
        positions = [
            (str(operands[0]), float(matrix[4]), float(matrix[5]))
            for (matrix, previous), (operands, operator)
            in pairwise(page.get_contents().operations)
            if previous == b"Tm" and operator == b"Tj"
        ]
        headings = [(label, x, y) for label, x, y in positions if label in expected_headings]
        assert [label for label, _, _ in headings] == expected_headings
        assert [x for _, x, _ in headings] == pytest.approx(column_x, abs=0.02)
        assert [y for _, _, y in headings] == pytest.approx([heading_y] * 3, abs=0.02)

        # The result and remarks fields use a 2 CSS px inset, or 1.5 PDF pt.
        for pattern, left in (
            (r"LAB-\d+$", column_x[0]),
            (r"(?:0$|R\d{2} START\.)", column_x[1] + 1.5),
            (r"M\d{2} line one", column_x[2] + 1.5),
        ):
            origins = [(x, y) for label, x, y in positions if re.match(pattern, label)]
            assert origins
            assert [x for x, _ in origins] == pytest.approx([left] * len(origins), abs=0.02)
            assert all(y < heading_y for _, y in origins)

    context = create_render_context(report, data)
    plans = build_render_pages(context)
    assert len(plans) == len(pages) == pagination_summary(context).page_count
    for plan in plans:
        rows = [obj for obj, _ in plan.objects if obj.id.startswith("test_id__row")]
        assert rows
        first = rows[0]
        heading = next(obj for obj, _ in plan.objects if obj.id.startswith("department_heading"))
        assert first.y >= heading.y + heading.height
        assert all(obj.y + obj.height <= 382 for obj, _ in plan.objects if obj.band == "detail")


def test_dynamic_pagination_respects_top_bottom_margins_and_repeat_flags() -> None:
    payload = laboratory_template()
    payload["page"].update(
        margin_top=155, margin_bottom=775,
        pagination={"repeat_page_header": False, "repeat_page_footer": False},
    )
    data = laboratory_data(6)
    context = create_render_context(load(payload), data)
    pages = build_render_pages(context)
    assert len(pages) > 1
    for page in pages:
        assert all(155 <= obj.y and obj.y + obj.height <= 281
                   for obj, _ in page.objects if obj.band == "detail")
    assert all(obj.band not in {"page_header", "page_footer"} for obj, _ in pages[1].objects)
    payload["page"]["pagination"]["respect_margins"] = False
    assert len(build_render_pages(create_render_context(load(payload), data))) == 1


def test_html_uses_same_lines_and_escapes_untrusted_values() -> None:
    report = load(laboratory_template(grouped=True))
    data = laboratory_data(18)
    data["results"][0]["remarks"] = "<script>alert(1)</script>\n\nEnd of remark"
    html = render_html(report, data)
    assert "<script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "End of remark</span>" in html
    assert "></span>\n<span " in html
    assert "white-space: pre;" in html
    context = create_render_context(report, data)
    assert html.count('class="slim-report-page"') == pagination_summary(context).page_count


@pytest.mark.parametrize(
    ("value", "message"),
    [
        (("Long result text. " * 200), "taller than the available page body"),
        (("A" * 32_769), "exceeds 32,768 characters"),
        (("\n" * 1024), "character or line limit"),
        ("Unsupported \U0001f600", "U\u002b1F600"),
    ],
    ids=["page-body", "character-limit", "line-limit", "missing-glyph"],
)
def test_excessive_or_unsupported_values_are_controlled_errors(value: str, message: str) -> None:
    report = load(laboratory_template(grouped=True))
    data = laboratory_data(1)
    data["results"][0]["result"] = value
    for render in (render_html, render_pdf):
        with pytest.raises(ReportValidationError) as error:
            render(report, data)
        assert message in str(error.value)


def test_pagination_disabled_still_measures_and_refuses_overflow() -> None:
    payload = laboratory_template(grouped=True)
    payload["page"]["pagination"] = {"enabled": False}
    report = load(payload)
    assert len(pdf_pages(report, laboratory_data(1))) == 1
    with pytest.raises(ReportValidationError, match="pagination disabled"):
        render_html(report, laboratory_data(7))


def test_fixed_wrapped_field_errors_and_legacy_field_stays_one_line() -> None:
    payload = laboratory_template()
    target = next(obj for obj in payload["objects"] if obj["id"] == "result_value")
    target["properties"]["can_grow"] = False
    data = laboratory_data(4)
    with pytest.raises(ReportValidationError, match="allocated height"):
        render_pdf(load(payload), data)
    target["properties"] = {}
    text = pdf_pages(load(payload), data)[0].extract_text()
    assert f"R02 START. {REMARK} R02 END." in text


def test_static_placement_preserves_horizontal_scope() -> None:
    payload = laboratory_template()
    report = load(payload)
    plan = build_render_pages(create_render_context(report, laboratory_data(1)))[0]
    objects = {obj.id: obj for obj, _ in plan.objects}
    assert objects["lab_name"].height > 28
    assert objects["header_subtitle"].y == pytest.approx(59 + objects["lab_name"].height - 28)
    assert objects["header_label"].y == 22
    assert objects["signatory"].y == 1000


def test_text_layout_json_round_trip_and_field_clip_is_rejected() -> None:
    payload = laboratory_template()
    target = next(obj for obj in payload["objects"] if obj["id"] == "result_value")
    serializer = JSONSerializer()
    reopened = serializer.loads(serializer.dumps(load(payload)))
    field = next(obj for obj in reopened.objects if obj.id == target["id"])
    assert all(field.properties[key] == val for key, val in target["properties"].items())
    assert field.style.resolved_values()["line_height"] == 1.3
    target["properties"].update(can_grow=False, text_overflow="clip")
    with pytest.raises(ReportValidationError, match="clip is only supported"):
        render_html(load(payload), laboratory_data(1))


def native_table_report(*, auto_height: bool, table_height: int = 165) -> Report:
    payload = laboratory_template(grouped=True)
    payload["bands"] = [band for band in payload["bands"] if band["type"].startswith("page_")
                        or band["id"] == "detail"]
    detail = next(band for band in payload["bands"] if band["id"] == "detail")
    detail.pop("repeat")
    payload["objects"] = [obj for obj in payload["objects"] if obj["band"].startswith("page_")]
    payload["objects"].append({
        "id": "results_table", "type": "table", "band": "detail",
        "x": 36, "y": 150, "width": 640, "height": table_height,
        "properties": {
            "data_path": "results", "autoHeight": auto_height,
            "columns": [
                {"id": "test", "label": "Assay", "binding": "test", "width": 1},
                {"id": "result", "label": "Measured Result", "binding": "result",
                 "width": 2, "wrap": True},
                {"id": "remarks", "label": "Measured Remarks", "binding": "remarks",
                 "width": 2, "wrap": True},
            ],
        },
    })
    return load(payload)


@pytest.mark.parametrize("auto_height", [True, False])
def test_native_table_wraps_without_losing_rows_and_repeats_columns(auto_height: bool) -> None:
    data = laboratory_data(12)
    report = native_table_report(auto_height=auto_height)
    pages = pdf_pages(report, data)
    extracted = [page.extract_text() for page in pages]
    assert len(pages) > 1
    assert all("Measured Result" in text and "Measured Remarks" in text for text in extracted)
    assert TOKEN in "".join("".join(extracted).split())
    assert "LAB-01 0 M01 line one" in " ".join(extracted[0].split())
    assert all(sum(text.count(f"LAB-{i:02d}") for text in extracted) == 1 for i in range(1, 13))
    html = render_html(report, data)
    assert html.count("Measured Result") == len(pages)
    assert "M12 END." in html
    data["results"][0]["result"] = "Oversized cell " * 250
    with pytest.raises(ReportValidationError, match="native table row is taller"):
        render_pdf(report, data)


@pytest.mark.parametrize("pagination", [True, False])
def test_fixed_wrapped_table_box_stops_before_the_footer(pagination: bool) -> None:
    report = native_table_report(auto_height=False, table_height=275)
    report.page.pagination["enabled"] = pagination
    data = laboratory_data(2)
    html = render_html(report, data)
    assert 'top: 150.0px; width: 640.0px; height: 232.0px' in html
    assert "Synthetic laboratory reviewer" in html

    page, = pdf_pages(report, data)
    table_boxes = [
        (float(y), float(height))
        for operands, operator in page.get_contents().operations
        if operator == b"re"
        for x, y, width, height in (operands,)
        if float(x) == 27 and float(width) == 480 and float(height) > 150
    ]
    assert table_boxes
    assert all((y, height) == pytest.approx((51, 174)) for y, height in table_boxes)
    assert "Synthetic laboratory reviewer" in page.extract_text()


def test_growth_moves_touching_objects_with_fractional_coordinates() -> None:
    report = load({
        "page": {"width": 8.5, "height": 11, "unit": "in"},
        "objects": [
            {
                "id": "result", "type": "text", "text": "First line\nSecond line",
                "x": 1, "y": 0.1, "width": 2, "height": 0.2,
                "properties": {"word_wrap": True, "can_grow": True},
            },
            {
                "id": "status", "type": "text", "text": "Checked",
                "x": 1, "y": 0.3, "width": 2, "height": 0.2,
            },
        ],
    })
    page, = build_render_pages(create_render_context(report))
    result, status = (obj for obj, _ in page.objects)
    assert result.height > 0.2
    assert status.y == pytest.approx(result.y + result.height)


@pytest.mark.parametrize(
    ("unit", "units_per_px"), [("in", 1 / 96), ("mm", 25.4 / 96), ("cm", 2.54 / 96)]
)
def test_grouped_wrapping_in_physical_page_units(unit: str, units_per_px: float) -> None:
    payload = laboratory_template(grouped=True)
    page = payload["page"]
    page["unit"] = unit
    for key in ("width", "height", "margin_top", "margin_bottom"):
        page[key] *= units_per_px
    for obj in payload["objects"]:
        for key in ("x", "y", "width", "height"):
            obj[key] *= units_per_px
        obj["style"]["font_size"] *= 0.75

    report = load(payload)
    data = laboratory_data(6)
    pages = pdf_pages(report, data)
    assert len(pages) == 3
    assert len(pages) == render_html(report, data).count('class="slim-report-page"')
    assert tuple(pages[0].mediabox)[2:] == pytest.approx((540, 337.5))
    text = "".join(page.extract_text() for page in pages)
    assert TOKEN in "".join(text.split())
    assert "M06 END." in text
    assert text.count("Synthetic laboratory reviewer") == len(pages)


def test_flask_preview_returns_controlled_error_without_partial_document(tmp_path: Path) -> None:
    from flask import Flask

    from slim_report_flask import FileSystemTemplateProvider, SlimReportDesigner

    app = Flask(__name__)
    SlimReportDesigner(app, template_provider=FileSystemTemplateProvider(tmp_path))
    client = app.test_client()
    template = laboratory_template(grouped=True)
    data = laboratory_data(1)
    response = client.post(
        "/report-designer/api/preview", json={"template": template, "data": data}
    )
    assert response.status_code == 200
    assert b"M01 END." in response.data
    data["results"][0]["result"] = "LONG " * 900
    response = client.post(
        "/report-designer/api/preview", json={"template": template, "data": data}
    )
    assert response.status_code == 400
    assert response.get_json()["error_detail"]["code"] == "report_text_layout"
    assert b"LONG LONG" not in response.data



def test_registered_truetype_and_base_font_unicode_extract_completely() -> None:
    from reportlab.pdfbase.ttfonts import TTFont

    font_path = Path(pdfmetrics.__file__).resolve().parent.parent / "fonts" / "Vera.ttf"
    pdfmetrics.registerFont(TTFont("SLIMQualificationVera", str(font_path)))
    payload = laboratory_template()
    target = next(obj for obj in payload["objects"] if obj["id"] == "result_value")
    data = laboratory_data(1)
    for font, value in (
        ("Helvetica", "Rate \u2264 0.2 \u00b5mol/L \u2013 analyte \u00b2"),
        ("SLIMQualificationVera", "Contr\u00f4le \u00e9chantillon \u00b2"),
    ):
        target["style"]["font_family"] = font
        data["results"][0]["result"] = value
        assert value in pdf_pages(load(payload), data)[0].extract_text()


def test_expansion_count_and_blocked_row_limit_are_bounded() -> None:
    report = load(laboratory_template())
    row = laboratory_data(1)["results"][0]
    with pytest.raises(ReportValidationError, match="layout object limit"):
        render_html(report, {"laboratory": LAB_NAME, "results": [row] * 10_001})
