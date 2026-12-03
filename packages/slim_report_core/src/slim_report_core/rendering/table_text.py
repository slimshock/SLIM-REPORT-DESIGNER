"""Native table styling, measurement, and wrapped row geometry."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from ..formula import evaluate_condition
from .context import (
    RenderContext,
    RenderObject,
    convert_unit,
    get_array_by_path,
    get_row_value,
    get_value_by_path,
    object_pt,
)
from .text_flow import MAX_LAYOUT_OBJECTS, TextBudget
from .text_layout import FIT_TOLERANCE, TextLayout, font_size_pt, measure_text, text_error


@dataclass(frozen=True)
class TableTextRow:
    height: float
    cells: list[TextLayout | None]


@dataclass(frozen=True)
class TableTextPage:
    rows: list[TableTextRow]
    box_height_pt: float


@dataclass(frozen=True)
class TableText:
    spec: dict[str, Any]
    rows: list[Any]
    header_height: float
    row_height: float
    widths: list[float]
    box_height_pt: float

    @property
    def capacity(self) -> float:
        return self.box_height_pt - self.header_height

    def measure_rows(
        self, obj: RenderObject, context: RenderContext, budget: TextBudget
    ) -> Iterator[TableTextRow]:
        columns = self.spec["columns"]
        if len(self.rows) * max(len(columns), 1) > MAX_LAYOUT_OBJECTS:
            raise text_error(obj.id, "native table exceeds the layout cell limit")
        for index, raw in enumerate(self.rows):
            row = raw if isinstance(raw, dict) else {}
            height = self.row_height
            cells: list[TextLayout | None] = []
            if not is_section_table_row(row):
                for column, width in zip(columns, self.widths, strict=True):
                    style = table_resolved_cell_style(column, row, self.spec, context)
                    layout = None
                    if style["wrap"]:
                        value = table_cell_value(column, row, self.spec["data_path"], context)
                        budget.charge_characters(len(value))
                        size = font_size_pt(style["font_size"], context)
                        font = "Helvetica-Bold" if style["bold"] else "Helvetica"
                        layout = measure_text(
                            f"{obj.id} row {index + 1} column {column['id']}",
                            value, width, font, size, padding=4,
                        )
                        budget.charge_lines(len(layout.lines))
                        height = max(height, layout.height)
                    cells.append(layout)
            yield TableTextRow(height, cells)


def prepare_table_text(
    obj: RenderObject, context: RenderContext, *, top: float, bottom: float
) -> TableText | None:
    """Return a measured-table specification, leaving legacy tables on their normal path."""
    spec = table_spec(obj)
    columns = spec["columns"]
    if not any(column["wrap"] for column in columns) and not any(
        isinstance(rule, dict) and isinstance(rule.get("style"), dict) and rule["style"].get("wrap")
        for rule in spec["conditional_formatting"]
    ):
        return None
    x, y, width, height = object_pt(obj, context.page.unit)
    available = convert_unit(bottom, "px", "pt") - y
    if (
        y < convert_unit(top, "px", "pt") - FIT_TOLERANCE
        or x < -FIT_TOLERANCE
        or x + width > context.page.width_pt + FIT_TOLERANCE
    ):
        raise text_error(obj.id, "native table extends outside its band or page")
    if not spec["auto_height"]:
        available = min(available, height)
    header = spec["header"]
    header_height = (
        table_length_pt(header["height"], context) if header["visible"] else 0.0
    )
    row_height = table_length_pt(spec["row"]["height"], context)
    rows = get_array_by_path(context.data, spec["data_path"])
    empty_height = row_height if not rows and spec["empty_message"] else 0.0
    if header_height + empty_height > available + FIT_TOLERANCE:
        raise text_error(obj.id, "native table heading or empty row exceeds the page body")
    return TableText(
        spec, rows, header_height, row_height, table_column_widths(columns, width),
        available,
    )


def standalone_table_text(obj: RenderObject, context: RenderContext) -> TableTextPage | None:
    if obj.table_text is not None:
        return obj.table_text

    from .pagination import get_pagination_settings, measured_body_limits

    band = next((item for item in context.bands if item.id == obj.band), None)
    if obj.band == "detail":
        top, bottom = measured_body_limits(context, None, get_pagination_settings(context))
    elif band:
        top, bottom = band.y, min(band.y + band.height, context.page.height_px)
    else:
        top, bottom = 0.0, context.page.height_px
    table = prepare_table_text(obj, context, top=top, bottom=bottom)
    if table is None:
        return None
    rows = list(table.measure_rows(obj, context, TextBudget()))
    if sum(row.height for row in rows) > table.capacity + FIT_TOLERANCE:
        raise text_error(obj.id, "native table rows exceed the available page body")
    return TableTextPage(rows, table.box_height_pt)


def table_length_pt(value: Any, context: RenderContext) -> float:
    length = float(value or 0)
    if context.page.unit == "px":
        return convert_unit(length, "px", "pt")
    return length


def table_column_widths(columns: list[dict[str, Any]], table_width: float) -> list[float]:
    raw_widths = [max(float(column.get("width", 0) or 0), 0) for column in columns]
    total = sum(raw_widths)
    if total <= 0:
        return [table_width / max(len(columns), 1)] * len(columns)
    return [table_width * raw / total for raw in raw_widths]


def table_cell_value(
    column: dict[str, Any],
    row: dict[str, Any],
    data_path: str,
    context: RenderContext,
) -> str:
    binding = str(column.get("binding", "") or column.get("field", "") or column.get("id", ""))
    value = get_row_value(row, binding, data_path)
    if value in ("", None):
        value = get_value_by_path(context.data, binding)
    return "" if value is None else str(value)


def table_spec(obj: RenderObject) -> dict[str, Any]:
    properties = obj.properties or {}
    columns = properties.get("columns")
    if not isinstance(columns, list) or not columns:
        columns = [
            {
                "id": "column_1",
                "label": "Column 1",
                "binding": "column_1",
                "width": 120,
                "align": "left",
            },
            {
                "id": "column_2",
                "label": "Column 2",
                "binding": "column_2",
                "width": 120,
                "align": "left",
            },
            {
                "id": "column_3",
                "label": "Column 3",
                "binding": "column_3",
                "width": 120,
                "align": "left",
            },
        ]
    header = _normalize_table_style_mapping(_dict_value(properties.get("headerStyle")))
    header.update(_normalize_table_style_mapping(_dict_value(properties.get("header_style"))))
    header.update(_dict_value(properties.get("header")))
    row = _normalize_table_style_mapping(_dict_value(properties.get("bodyStyle")))
    row.update(_normalize_table_style_mapping(_dict_value(properties.get("body_style"))))
    row.update(_dict_value(properties.get("row")))
    border = _dict_value(properties.get("border"))
    grid = _normalize_grid(_dict_value(properties.get("grid")))
    section = _normalize_table_style_mapping(_dict_value(properties.get("sectionStyle")))
    section.update(_normalize_table_style_mapping(_dict_value(properties.get("section_style"))))
    return {
        "data_path": str(
            properties.get("data_path")
            or properties.get("dataSource")
            or properties.get("data_source")
            or properties.get("binding")
            or ""
        ),
        "columns": [_normalize_table_column(column, index) for index, column in enumerate(columns)],
        "header": {
            "visible": True,
            "height": 24,
            "background_color": "#e5e7eb",
            "color": "#111827",
            "font_size": 10,
            "bold": True,
            **header,
            **_optional_bool("visible", properties.get("showHeader")),
            **_optional_number("height", properties.get("headerHeight")),
        },
        "row": {
            "height": 22,
            "background_color": "#ffffff",
            "alternate_background_color": "#f9fafb",
            "color": "#111827",
            "font_size": 10,
            **row,
            **_optional_number("height", properties.get("rowHeight")),
        },
        "border": {
            "show": True,
            "width": 1,
            "color": "#d1d5db",
            **border,
        },
        "grid": {
            "show_horizontal": False,
            "show_vertical": False,
            "width": 1,
            "color": "#d1d5db",
            **grid,
        },
        "section": {
            "background_color": "#ffffff",
            "color": "#111827",
            "font_size": 10,
            "bold": True,
            "align": "left",
            **section,
        },
        "conditional_formatting": _table_condition_rules(properties),
        "auto_height": bool(properties.get("autoHeight", properties.get("auto_height", True))),
        "empty_message": str(properties.get("empty_message", "")),
    }


def _normalize_table_column(column: Any, index: int) -> dict[str, Any]:
    mapping = _dict_value(column)
    style = _normalize_table_style_mapping(mapping)
    binding = str(
        mapping.get("binding") or mapping.get("field") or mapping.get("id") or f"column_{index + 1}"
    )
    label = (
        mapping.get("label")
        or mapping.get("title")
        or binding.replace("_", " ").title()
        or f"Column {index + 1}"
    )
    normalized = {
        "id": str(mapping.get("id") or binding or f"column_{index + 1}"),
        "label": str(label),
        "title": str(label),
        "field": binding,
        "binding": binding,
        "width": float(mapping.get("width", 120) or 120),
        "align": str(mapping.get("align", "left") or "left"),
        "bold": style.get("bold", _font_weight_is_bold(mapping.get("fontWeight"))),
        "wrap": bool(mapping.get("wrap", False)),
    }
    if style.get("font_size", mapping.get("font_size", mapping.get("fontSize"))) not in (None, ""):
        normalized["font_size"] = style.get(
            "font_size",
            mapping.get("font_size", mapping.get("fontSize")),
        )
    if style.get("color", mapping.get("color")):
        normalized["color"] = style.get("color", mapping.get("color"))
    return normalized


def _dict_value(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, dict) else {}


def is_section_table_row(row: dict[str, Any]) -> bool:
    return str(row.get("row_type") or row.get("type") or "").strip().lower() == "section"


def table_resolved_cell_style(
    column: dict[str, Any],
    row: dict[str, Any],
    spec: dict[str, Any],
    context: RenderContext,
) -> dict[str, Any]:
    style = {
        "color": spec["row"].get("color", "#111827"),
        "background_color": spec["row"].get("background_color", "#ffffff"),
        "font_size": spec["row"].get("font_size", 10),
        "bold": spec["row"].get("bold", False),
        "align": column.get("align", spec["row"].get("align", "left")),
        "wrap": column.get("wrap", False),
    }
    for key in ("color", "background_color", "font_size", "bold", "align", "wrap"):
        if key in column:
            style[key] = column[key]
    style.update(_table_conditional_style(row, column, spec, context))
    return style


def _table_conditional_style(
    row: dict[str, Any],
    column: dict[str, Any],
    spec: dict[str, Any],
    context: RenderContext,
) -> dict[str, Any]:
    resolved: dict[str, Any] = {}
    rules = spec.get("conditional_formatting")
    if not isinstance(rules, list):
        return resolved
    data = {**dict(context.data), **row, "row": row, "column": column}
    for rule in rules:
        if not isinstance(rule, dict):
            continue
        column_id = str(rule.get("column") or rule.get("column_id") or "").strip()
        if column_id and column_id not in {str(column.get("id")), str(column.get("binding"))}:
            continue
        condition = str(rule.get("when") or rule.get("condition") or "").strip()
        if not condition:
            continue
        if evaluate_condition(
            condition,
            data,
            resolver=lambda identifier: get_value_by_path(data, identifier),
        ):
            style = rule.get("style")
            if isinstance(style, dict):
                resolved.update(_normalize_table_style_mapping(style))
    return resolved


def _normalize_table_style_mapping(mapping: dict[str, Any]) -> dict[str, Any]:
    resolved = dict(mapping)
    aliases = {
        "fontSize": "font_size",
        "fontWeight": "font_weight",
        "backgroundColor": "background_color",
        "textColor": "color",
    }
    for source, target in aliases.items():
        if source in resolved and target not in resolved:
            resolved[target] = resolved[source]
    if "font_weight" in resolved and "bold" not in resolved:
        resolved["bold"] = _font_weight_is_bold(resolved["font_weight"])
    if "font_size" in resolved:
        resolved["font_size"] = float(resolved.get("font_size") or 10)
    return resolved


def _normalize_grid(mapping: dict[str, Any]) -> dict[str, Any]:
    resolved = dict(mapping)
    if "showHorizontal" in resolved:
        resolved["show_horizontal"] = bool(resolved["showHorizontal"])
    if "showVertical" in resolved:
        resolved["show_vertical"] = bool(resolved["showVertical"])
    return resolved


def _table_condition_rules(properties: dict[str, Any]) -> list[dict[str, Any]]:
    rules = properties.get("conditionalFormatting", properties.get("conditional_formatting", []))
    return list(rules) if isinstance(rules, list) else []


def _optional_bool(key: str, value: Any) -> dict[str, bool]:
    return {key: bool(value)} if value is not None else {}


def _optional_number(key: str, value: Any) -> dict[str, float]:
    if value is None:
        return {}
    return {key: float(value or 0)}


def _font_weight_is_bold(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in {"bold", "700", "800", "900", "true"}
