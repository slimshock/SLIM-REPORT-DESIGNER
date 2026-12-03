"""Synthetic lab reports for wrapping tests and local visual qualification."""

from __future__ import annotations

from typing import Any

from slim_report_core import Report
from slim_report_core.serialization import JSONSerializer

LAB_NAME = "North Harbor Reference Laboratory for Hematology, Chemistry and Molecular Diagnostics"
REMARK = "Specimen reviewed under the synthetic quality protocol. Repeat analysis confirmed."
TOKEN = "ABCDEFGHIJKLMNOPQRSTUVWXYZ" * 4


def laboratory_template(*, grouped: bool = False) -> dict[str, Any]:
    width, height = (720, 450) if grouped else (816, 1056)
    header_height = 144
    footer_height = 68
    detail_top = header_height + (28 if grouped else 0)
    left = 36
    result_left = 168
    note_left = 430 if grouped else 474
    note_width = width - note_left - 36
    footer_top = height - footer_height
    ink = "#142438"
    blue = "#1c4b69"

    def text(
        key: str, value: str, x: float, y: float, w: float, h: float,
        *, band: str = "detail", binding: bool = False, layout: bool = False,
        **style: Any,
    ) -> dict[str, Any]:
        kind = "field" if binding else "text"
        content = {"binding" if binding else "text": value}
        properties = {"word_wrap": True, "can_grow": True, "text_padding": 2} if layout else {}
        return {
            "id": key, "type": kind, "band": band, "x": x, "y": y, "width": w, "height": h,
            **content, "properties": properties,
            "style": {"font_size": 13, "color": ink, **style},
        }

    objects = [
        text("lab_name", "laboratory", left, 22, width - 170, 28, band="page_header",
             binding=True, layout=True, font_size=22, bold=True, color=blue),
        text("header_label", "SYNTHETIC", width - 120, 22, 84, 18, band="page_header",
             bold=True, align="right", color=blue),
        text("header_subtitle", "LABORATORY RESULTS / TRAINING SAMPLE", left, 59, 440, 18,
             band="page_header", font_size=12, color=blue),
        text("test_heading", "Test", left, 100, 94, 17, band="page_header", bold=True),
        text("result_heading", "Result", result_left, 100, 120, 17, band="page_header", bold=True),
        text("remark_heading", "Remarks", note_left, 100, 110, 17, band="page_header", bold=True),
        text("test_id", "test", left, detail_top + 5, 112, 20, binding=True, bold=True),
        text("result_value", "result", result_left, detail_top + 4, note_left - result_left - 16,
             22, binding=True, layout=True, line_height=1.3, background_color="#f0f5f8"),
        text("remarks", "remarks", note_left, detail_top + 4, note_width, 22, binding=True,
             layout=True, line_height=1.3, background_color="#f6f8fa"),
        text("row_status", "status", result_left, detail_top + 29, 160, 14, binding=True,
             font_size=10, color=blue),
        text("signatory", "Reviewed by: Synthetic laboratory reviewer", left, footer_top + 12,
             340, 17, band="page_footer", font_size=12, bold=True),
        text("page_count", "Page {{page.number}} of {{page.total_pages}}",
             width - 156, footer_top + 12, 120, 17, band="page_footer",
             font_size=12, align="right"),
        text("footer_note", "Training specimen only", left, footer_top + 34, 270, 17,
             band="page_footer", font_size=11, color=blue),
    ]
    bands: list[dict[str, Any]] = [
        {"id": "page_header", "type": "page_header", "height": header_height},
        {"id": "detail", "type": "detail", "y": detail_top, "height": footer_top - detail_top,
         "repeat": {"enabled": True, "data_path": "results", "row_height": 49}},
        {"id": "page_footer", "type": "page_footer", "height": footer_height,
         "background_color": "#eaf1f5"},
    ]
    if grouped:
        bands.extend([
            {"id": "department", "type": "group_header", "y": header_height, "height": 28,
             "background_color": "#dce9ef", "group": {"field": "section"}},
            {"id": "department_end", "type": "group_footer", "height": 24},
        ])
        objects.extend([
            text("department_heading", "{{group.value}}", left, header_height + 4, 390, 20,
                 band="department", layout=True, bold=True, color=blue),
            text("department_total", "{{group.value}} total: {{group.count}}",
                 left, footer_top - 22,
                 390, 18, band="department_end", color=blue, font_size=11),
        ])
    page = {"width": width, "height": height, "orientation": "landscape" if grouped else "portrait"}
    if not grouped:
        page["size"] = "letter"
    return {
        "version": "1.0",
        "metadata": {"title": "Synthetic Laboratory Results"},
        "page": {**page, "unit": "px", "margin_top": 20, "margin_bottom": 34},
        "bands": bands,
        "objects": objects,
    }


def laboratory_data(count: int) -> dict[str, Any]:
    rows = []
    for index in range(1, count + 1):
        result: str | int = f"R{index:02d} START. {REMARK} R{index:02d} END."
        remarks = f"M{index:02d} line one < A & B >.\n\nFollow-up: 12 µmol/L. M{index:02d} END."
        if index == 1:
            result = 0
        if index == 2:
            remarks = ""
        if index == 3:
            result = f"R03 START. {TOKEN} R03 END."
        rows.append({
            "test": f"LAB-{index:02d}", "section": "Hematology" if index <= 9 else "Chemistry",
            "result": result, "remarks": remarks, "status": f"Checked {index:02d}",
        })
    return {"laboratory": LAB_NAME, "results": rows}


def laboratory_report(*, grouped: bool = False) -> Report:
    return JSONSerializer().load_mapping(laboratory_template(grouped=grouped))
