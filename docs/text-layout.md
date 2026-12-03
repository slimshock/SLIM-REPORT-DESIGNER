# Text wrapping, vertical growth and pagination

Text and field objects can use measured layout in server-rendered HTML and PDF. The Designer Inspector exposes **Text wrapping**, **Vertical growth** and **Line spacing** under **Text Layout**. A text label can contain explicit line breaks.

## Template properties

These properties use the existing object and style dictionaries. The template version stays the same. Save, reopen, import and export preserve the settings.

```json
{
  "id": "result_notes",
  "type": "field",
  "binding": "results[].remarks",
  "band": "detail",
  "x": 220,
  "y": 160,
  "width": 300,
  "height": 20,
  "style": {
    "font_family": "Arial",
    "font_size": 12,
    "line_height": 1.3
  },
  "properties": {
    "word_wrap": true,
    "can_grow": true,
    "text_padding": 2,
    "text_overflow": "error"
  }
}
```

| Property | Values and effect |
| --- | --- |
| `properties.word_wrap` | Boolean. `true` breaks at spaces when possible and splits long unbroken sequences when necessary. Explicit `false` selects a single line when growth is off. |
| `properties.can_grow` | Boolean. `true` makes the configured height a minimum. With wrapping off, explicit newlines still create lines. |
| `style.line_height` | A baseline-spacing multiplier from 0.5 to 5, defaulting to 1.2. The renderer uses at least the measured glyph height. |
| `properties.text_padding` | Uniform inset from 0 to 512 CSS pixels, defaulting to 0. |
| `properties.text_overflow` | `error` by default. `clip` is available for fixed-height text labels. Fields and growing objects require `error`. |

Templates without the four object properties retain their existing HTML and PDF behavior. Setting an object property opts that object into measured layout. Text is plain data. Line breaks and blank lines carry layout meaning. CRLF and CR normalize to newlines, and tabs render as four spaces.

## Fixed bands and repeating rows

Object coordinates stay page-absolute in the template's page unit. The renderer keeps each growing object's x position and width. Within the same band or row, a following object moves down if its original top was at or below the growing object's original bottom and their horizontal spans intersect. The move preserves the original gap. Side-by-side columns keep their original vertical alignment, and originally overlapping elements retain their template stacking. A growing fixed band object must still fit within its configured band. Increase the band height in the Designer when a fixed header or footer needs more room.

A measured repeating Detail row reserves at least the configured `row_height`. It also reserves enough space for its tallest content, including followers and the template's trailing row gap. With pagination enabled, whole rows move to the next page. The planner honors the top and bottom margins when `respect_margins` is enabled, reserves the page header and footer regions, and repeats those bands according to the page settings. A group heading stays with its first row on each page. A group footer stays with its last row when the block fits together on a fresh page. A group footer that needs its own page uses the normal page header and footer settings.

## Native tables

A native table column's existing `wrap: true` setting enables measured cell wrapping in both renderers. The tallest wrapped cell determines each row's required height, with the style's row height as a minimum. An array-bound Detail table paginates its measured rows and repeats visible column headers. For a fixed-height table, its configured height also limits capacity on each page.
If the printable body is shorter, the table's background and border end at that boundary. Tables with no wrapping retain their existing fixed-row rendering. Table column headings, section labels and cells with wrapping disabled use their existing layout. Array-bound tables and repeating Detail rows have separate pagination paths.

## Limits and preview

A row that cannot fit into an empty page body raises a controlled rendering error. A group row must fit with its heading. With pagination disabled, content exceeding the first page raises an error. Page-number fields in fixed page bands use their final values during measurement. For page-dependent fields inside flow rows, reserve enough height for the final value.

Measured values support up to 32,768 characters and 1,024 rendered lines each. A measured report also has limits of 4,000,000 measured characters, 100,000 measured lines, 100,000 expanded objects or table cells, 2,000 pages, and 1,000 objects within a single measured band or row. Custom deployments can use a locally registered ReportLab TrueType font with the required glyphs. A missing glyph raises a layout error. Built-in PDF fonts can map equivalent character forms to the same code point during
text extraction. Where that distinction matters, use an embedded font with
distinct glyph mappings. Complex-script shaping and right-to-left reordering
are outside this feature. Flask reports rendering failures with the safe `report_text_layout` error code.

Server HTML and PDF share measured line breaks, object placement and page breaks. Browser font substitution can change glyph appearance and exact widths. The Designer canvas shows the configured text within the editing box. Use server Preview or PDF to inspect actual row growth and pagination. Static-only
Designer Preview requires a backend when measured layout is configured. Live
dataset preview measures its Detail rows with the same text layout rules and
continues to enforce its existing streaming and output limits.

The feature uses the existing ReportLab runtime and requires no network calls or additional runtime packages. On Windows, a frozen application should include ReportLab resources, any host-registered fonts, and the Designer's packaged static directory. The wheel format stays platform-independent. The three reporting distributions
declare Core Metadata 2.4 for compatibility with the release validator. The core `test` and `dev` extras
include pypdf for text-extraction assertions. The full and targeted suites were
qualified with pypdf 5.9.0, 6.21.4, and 7.2.0. The extras cap pypdf at 7.2.0.
Previously archived PDFs remain under the host application's storage and serving
policy. Layout is applied when a new report is rendered.
