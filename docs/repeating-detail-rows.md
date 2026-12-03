# Repeating Detail Rows

Repeating Detail rows let one Detail band render once per item in an array.

This feature is useful for lab result rows, invoice lines, itemized receipts, and other simple repeated record layouts.

## Repeat Settings

Repeating is configured on the Detail band:

```json
{
  "id": "detail",
  "type": "detail",
  "name": "Detail",
  "repeat": {
    "enabled": true,
    "data_path": "results",
    "row_height": 24,
    "preview_rows": 20,
    "empty_message": "No records"
  }
}
```

Settings:

- `data_path`: array path in render data
- `row_height`: vertical offset for fixed rows and minimum height for measured rows
- `preview_rows`: number of sample rows shown by the designer
- `empty_message`: message shown when no records exist

Only Detail band repeating is supported.

## Row-Relative Bindings

When a Detail band repeats over `results`, field bindings inside that band can resolve against the current row.

- `test` resolves against the current row.
- `results[].test` resolves against the current row when repeating over `results`.
- `results[0].test` resolves as an explicit global path.

Example row data:

```json
{
  "results": [
    {"test": "WBC", "value": "7.1"},
    {"test": "RBC", "value": "5.0"}
  ]
}
```

A field with `"binding": "test"` renders `WBC` in the first row and `RBC` in the second row.

## Canvas Repeated Sample Preview

The designer can use `data.sample` and `preview_rows` to show repeated rows on the canvas while editing.

## HTML and PDF Rendering

Server HTML preview and PDF export use the same row-relative bindings and page plan.
Rows with measured text can grow and advance subsequent rows by their measured height.
See [Text wrapping, vertical growth and pagination](text-layout.md) for object settings,
group placement, margin handling and whole-row page limits.

## Current Limitations

- Advanced pagination controls such as custom page breaks and widow/orphan rules are not implemented yet.
- Group headers/footers can surround repeated Detail rows, but advanced keep-together and group pagination controls are future work.
- Only Detail band repeating is supported.
