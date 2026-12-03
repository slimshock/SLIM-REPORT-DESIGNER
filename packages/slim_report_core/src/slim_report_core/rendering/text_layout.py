"""Plain-text measurement shared by PDF pagination and HTML preview."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from ..exceptions import TextLayoutError
from .context import (
    RenderContext,
    RenderObject,
    convert_unit,
    object_pt,
    resolve_object_value,
    resolve_repeated_object_value,
)

MAX_TEXT_LENGTH = 32_768
MAX_TEXT_LINES = 1024
FIT_TOLERANCE = 1e-6
TEXT_LAYOUT_KEYS = ("word_wrap", "can_grow", "text_overflow", "text_padding")


@dataclass(frozen=True)
class TextLine:
    text: str
    width: float


@dataclass(frozen=True)
class TextLayout:
    """Measured geometry in PDF points, using the same font used to draw the PDF."""

    lines: list[TextLine]
    font: str
    font_size: float
    padding: float
    ascent: float
    glyph_height: float
    leading: float
    clip: bool

    @property
    def height(self) -> float:
        if len(self.lines) == 1 and not self.lines[0].text:
            return 0
        return self.padding * 2 + self.glyph_height + (len(self.lines) - 1) * self.leading


def uses_text_layout(obj: RenderObject) -> bool:
    return obj.type in {"text", "field"} and any(key in obj.properties for key in TEXT_LAYOUT_KEYS)


def resolve_layout_value(obj: RenderObject, context: RenderContext) -> str:
    if obj.resolved_text is not None:
        return obj.resolved_text
    row = context.data.get("__slim_row__")
    if isinstance(row, Mapping):
        return resolve_repeated_object_value(
            obj, context.data, row, str(context.data.get("__slim_repeat_path__", ""))
        )
    return resolve_object_value(obj, context.data)


def measure_object_text(obj: RenderObject, context: RenderContext, value: str) -> TextLayout:
    _, _, width, _ = object_pt(obj, context.page.unit)
    style = obj.style
    props = obj.properties
    wrap = props.get("word_wrap", False)
    grow = props.get("can_grow", False)
    overflow = props.get("text_overflow", "error")
    if not isinstance(wrap, bool) or not isinstance(grow, bool):
        raise text_error(obj.id, "word_wrap and can_grow must be booleans")
    if overflow not in ("error", "clip"):
        raise text_error(obj.id, "text_overflow must be error or clip")
    if overflow == "clip" and (obj.type == "field" or grow):
        raise text_error(obj.id, "clip is only supported for fixed-height text labels")

    raw_size = _number(obj.id, "font_size", style.get("font_size", 12), 1, 512)
    padding = _number(obj.id, "text_padding", props.get("text_padding", 0), 0, 512)
    spacing = _number(obj.id, "line_height", style.get("line_height", 1.2), 0.5, 5)
    return measure_text(
        obj.id,
        value,
        width,
        font_name(
            str(style.get("font_family", "Helvetica")),
            bold=bool(style.get("bold", False)),
            italic=bool(style.get("italic", False)),
            registered=True,
        ),
        font_size_pt(raw_size, context),
        padding=convert_unit(padding, "px", "pt"),
        spacing=spacing,
        wrap=wrap,
        multiline=wrap or grow,
        clip=overflow == "clip",
        underline=bool(style.get("underline", False)),
    )


def measure_text(
    label: str,
    value: str,
    width: float,
    font: str,
    size: float,
    *,
    padding: float = 0,
    spacing: float = 1.2,
    wrap: bool = True,
    multiline: bool = True,
    clip: bool = False,
    underline: bool = False,
) -> TextLayout:
    from reportlab.pdfbase import pdfmetrics  # type: ignore[import-untyped, unused-ignore]

    if not math.isfinite(width) or not 0 < size <= 512:
        raise text_error(label, "invalid text box width or font size")
    if len(value) > MAX_TEXT_LENGTH:
        raise text_error(label, f"text exceeds {MAX_TEXT_LENGTH:,} characters")
    value = value.replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ")
    if len(value) > MAX_TEXT_LENGTH or value.count("\n") >= MAX_TEXT_LINES:
        raise text_error(label, "text exceeds the character or line limit")
    if not multiline and "\n" in value:
        raise text_error(label, "single-line text contains a newline")

    inner_width = width - 2 * padding
    if inner_width <= 0 and value:
        raise text_error(label, "text has no usable width")
    char_widths: dict[str, float] = {}
    for char in set(value) - {"\n"}:
        advance = _glyph_width(font, char)
        if advance is None:
            raise text_error(label, f"font {font} cannot render U+{ord(char):04X}")
        char_widths[char] = advance * size

    lines: list[TextLine] = []
    for paragraph in value.split("\n"):
        if wrap and paragraph:
            lines.extend(_wrap_paragraph(label, paragraph, char_widths, inner_width, clip))
        else:
            line_width = sum(char_widths[char] for char in paragraph)
            if line_width > max(inner_width, 0) + FIT_TOLERANCE and not clip:
                raise text_error(label, "text exceeds the available width")
            lines.append(TextLine(paragraph, line_width))
        if len(lines) > MAX_TEXT_LINES:
            raise text_error(label, f"text exceeds {MAX_TEXT_LINES:,} lines")

    ascent, descent = pdfmetrics.getAscentDescent(font, size)
    underline_depth = 1 + max(size / 16, 0.5) / 2 if underline else 0
    glyph_height = ascent + max(-descent, underline_depth)
    return TextLayout(
        lines, font, size, padding, ascent, glyph_height, max(size * spacing, glyph_height), clip
    )


def _wrap_paragraph(
    label: str,
    paragraph: str,
    widths: dict[str, float],
    available: float,
    clip: bool,
) -> list[TextLine]:
    lines: list[TextLine] = []
    start = end = break_at = 0
    line_width = break_width = 0.0
    while end < len(paragraph):
        char = paragraph[end]
        width = widths[char]
        if end > start and line_width + width > available + FIT_TOLERANCE:
            if break_at > start:
                lines.append(TextLine(paragraph[start:break_at], break_width))
                start, line_width = break_at, line_width - break_width
            else:
                lines.append(TextLine(paragraph[start:end], line_width))
                start, line_width = end, 0.0
            if len(lines) >= MAX_TEXT_LINES:
                raise text_error(label, f"text exceeds {MAX_TEXT_LINES:,} lines")
            continue
        if width > available + FIT_TOLERANCE and not clip:
            raise text_error(label, f"U+{ord(char):04X} is wider than the available text width")
        line_width += width
        end += 1
        if char == " ":
            break_at, break_width = end, line_width
    lines.append(TextLine(paragraph[start:], line_width))
    return lines


@lru_cache(maxsize=8192)
def _glyph_width(font: str, char: str) -> float | None:
    from reportlab.lib.rl_accel import unicode2T1  # type: ignore[import-untyped, unused-ignore]
    from reportlab.pdfbase import pdfmetrics  # type: ignore[import-untyped, unused-ignore]

    if ord(char) < 32 or 127 <= ord(char) < 160:
        return None
    face = pdfmetrics.getFont(font)
    if face._dynamicFont:
        if ord(char) not in face.face.charToGlyph:
            return None
    else:
        if not hasattr(face, "substitutionFonts"):
            return None
        for actual, encoded in unicode2T1(char, [face, *face.substitutionFonts]):
            if actual is face._notdefFont and encoded == face._notdefChar:
                return None
    return float(pdfmetrics.stringWidth(char, font, 1))


def assert_text_height(label: str, layout: TextLayout, available: float) -> None:
    if layout.height > available + FIT_TOLERANCE and not layout.clip:
        raise text_error(label, "text exceeds allocated height; enable vertical growth or resize")


def text_error(label: str, reason: str) -> TextLayoutError:
    return TextLayoutError(f"Text layout for {label}: {reason}.")


def _number(label: str, key: str, value: Any, minimum: float, maximum: float) -> float:
    try:
        number = float(value)
    except (ValueError, TypeError, OverflowError):
        number = math.nan
    if not minimum <= number <= maximum:
        raise text_error(label, f"{key} must be between {minimum:g} and {maximum:g}")
    return number


def font_size_pt(value: Any, context: RenderContext) -> float:
    size = float(value or 12)
    return convert_unit(size, "px", "pt") if context.page.unit == "px" else size


def font_name(font_family: str, *, bold: bool, italic: bool, registered: bool = False) -> str:
    families = {
        "Times-Roman": ("Times-Roman", "Times-Bold", "Times-Italic", "Times-BoldItalic"),
        "Courier": ("Courier", "Courier-Bold", "Courier-Oblique", "Courier-BoldOblique"),
        "Helvetica": ("Helvetica", "Helvetica-Bold", "Helvetica-Oblique", "Helvetica-BoldOblique"),
    }
    if registered and font_family not in families:
        from reportlab.lib.fonts import tt2ps  # type: ignore[import-untyped, unused-ignore]
        from reportlab.pdfbase import pdfmetrics  # type: ignore[import-untyped, unused-ignore]

        try:
            name = str(tt2ps(font_family, int(bold), int(italic)))
        except ValueError:
            name = font_family
        if name in pdfmetrics.getRegisteredFontNames():
            return name
    return families.get(font_family, families["Helvetica"])[int(bold) + 2 * int(italic)]
