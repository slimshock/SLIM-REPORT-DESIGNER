"""Measure and place text within a fixed band or a single flow row."""

from __future__ import annotations

from dataclasses import dataclass, replace

from .context import (
    RenderContext,
    RenderObject,
    convert_unit,
    object_with_conditional_style,
)
from .text_layout import (
    FIT_TOLERANCE,
    assert_text_height,
    measure_object_text,
    resolve_layout_value,
    text_error,
    uses_text_layout,
)

MAX_LAYOUT_OBJECTS = 100_000
MAX_LAYOUT_PAGES = 2_000
MAX_LAYOUT_CHARACTERS = 4_000_000
MAX_LAYOUT_LINES = 100_000
MAX_SCOPE_OBJECTS = 1_000


@dataclass
class TextBudget:
    characters: int = 0
    lines: int = 0

    def charge_characters(self, size: int) -> None:
        self.characters += size
        if self.characters > MAX_LAYOUT_CHARACTERS:
            raise text_error("report", "measured text exceeds the report character limit")

    def charge_lines(self, size: int) -> None:
        self.lines += size
        if self.lines > MAX_LAYOUT_LINES:
            raise text_error("report", "measured text exceeds the report line limit")


def measure_scope(
    objects: list[RenderObject], context: RenderContext, budget: TextBudget
) -> list[RenderObject]:
    """Grow text and move later, horizontally intersecting objects within this scope."""
    if not any(uses_text_layout(obj) for obj in objects):
        return objects
    if len(objects) > MAX_SCOPE_OBJECTS:
        raise text_error("band", "too many objects in one layout scope")

    unit = context.page.unit
    edge_tolerance = convert_unit(FIT_TOLERANCE, "pt", unit)
    moved: list[tuple[RenderObject, RenderObject]] = []
    placed: dict[int, RenderObject] = {}
    for index, obj in sorted(enumerate(objects), key=lambda item: item[1].y):
        if not obj.visible:
            continue
        styled = object_with_conditional_style(obj, context.data)
        if styled is None:
            continue
        height = obj.height
        if uses_text_layout(obj):
            value = resolve_layout_value(styled, context)
            budget.charge_characters(len(value))
            layout = measure_object_text(styled, context, value)
            budget.charge_lines(len(layout.lines))
            if obj.properties.get("can_grow") is True:
                height = max(height, convert_unit(layout.height, "pt", unit))
            assert_text_height(obj.id, layout, convert_unit(height, unit, "pt"))
        y = obj.y
        for original, expanded in moved:
            if not (obj.x < original.x + original.width and original.x < obj.x + obj.width):
                continue
            original_bottom = original.y + original.height
            expanded_bottom = expanded.y + expanded.height
            if original_bottom <= obj.y + edge_tolerance:
                y = max(y, obj.y + expanded_bottom - original_bottom)
        rendered = replace(obj, y=y, height=height) if (y, height) != (obj.y, obj.height) else obj
        placed[index] = rendered
        if rendered is not obj:
            moved.append((obj, rendered))
    return [placed[index] for index in sorted(placed)]


def assert_object_bounds(
    obj: RenderObject,
    context: RenderContext,
    top: float,
    bottom: float,
    *,
    check_width: bool = True,
) -> None:
    """Ensure an allocated object stays within its band and physical page."""
    x = convert_unit(obj.x, context.page.unit, "px")
    y = convert_unit(obj.y, context.page.unit, "px")
    w = convert_unit(obj.width, context.page.unit, "px")
    h = convert_unit(obj.height, context.page.unit, "px")
    if (
        (check_width and (x < -FIT_TOLERANCE or x + w > context.page.width_px + FIT_TOLERANCE))
        or y < max(top, 0) - FIT_TOLERANCE
        or y + h > min(bottom, context.page.height_px) + FIT_TOLERANCE
    ):
        raise text_error(obj.id, "object extends outside its band or page")
