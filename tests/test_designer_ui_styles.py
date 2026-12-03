from __future__ import annotations

import re
import subprocess
from pathlib import Path


def test_canvas_delete_shortcut_does_not_use_backspace() -> None:
    source = (
        Path(__file__).resolve().parents[1]
        / "packages/slim_report_designer_ui/slim_report_designer_ui/static/js/canvas.js"
    ).read_text(encoding="utf-8")

    assert 'event.key === "Delete"' in source
    assert "Backspace" not in source


def test_inspector_alignment_controls_use_icons() -> None:
    inspector_source = (
        Path(__file__).resolve().parents[1]
        / "packages/slim_report_designer_ui/slim_report_designer_ui/static/js/inspector.js"
    ).read_text(encoding="utf-8")
    icons_source = (
        Path(__file__).resolve().parents[1]
        / "packages/slim_report_designer_ui/slim_report_designer_ui/static/js/icons.js"
    ).read_text(encoding="utf-8")

    for icon_name in [
        "align-left",
        "align-center",
        "align-right",
        "align-top",
        "align-middle",
        "align-bottom",
    ]:
        assert icon_name in inspector_source
        assert icon_name in icons_source

    assert "button.innerHTML" in inspector_source
    assert "sr-only" in inspector_source


def test_canvas_settings_helpers() -> None:
    module_path = (
        "./packages/slim_report_designer_ui/slim_report_designer_ui/static/js/canvas_settings.js"
    )
    script = """
import {
  defaultCanvasSettings,
  gridSizeForUnit,
  normalizeCanvasSettings,
  screenDeltaToRealDelta,
  snapValue,
  zoomIn,
  zoomOut,
  zoomPercent
} from '__MODULE_PATH__';

const defaults = defaultCanvasSettings();
if (defaults.zoom !== 1 || defaults.grid_size !== 10) {
  throw new Error('canvas defaults invalid');
}
if (!defaults.show_grid || !defaults.snap_to_grid) {
  throw new Error('canvas boolean defaults invalid');
}
if (snapValue(14, 10) !== 10 || snapValue(16, 10) !== 20) {
  throw new Error('snap helper invalid');
}
if (screenDeltaToRealDelta(50, 2) !== 25) {
  throw new Error('zoom delta helper invalid');
}
if (gridSizeForUnit({ grid_size: 10 }, 2) !== 5) {
  throw new Error('grid unit helper invalid');
}
if (zoomIn(1) !== 1.25 || zoomOut(1) !== 0.75 || zoomPercent(1.25) !== '125%') {
  throw new Error('zoom step helper invalid');
}

const normalized = normalizeCanvasSettings({
  zoom: 99,
  grid_size: -5,
  show_grid: false,
  snap_to_grid: false
});
if (normalized.zoom !== 2 || normalized.grid_size !== 1) {
  throw new Error('canvas settings clamp invalid');
}
if (normalized.show_grid || normalized.snap_to_grid) {
  throw new Error('canvas settings boolean normalization invalid');
}
""".replace("__MODULE_PATH__", module_path)

    result = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=Path(__file__).resolve().parents[1],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr


def test_data_field_helpers_infer_nested_and_array_paths() -> None:
    module_path = (
        "./packages/slim_report_designer_ui/slim_report_designer_ui/static/js/data_fields.js"
    )
    script = """
import {
  conditionalStyleResult,
  evaluateCondition,
  evaluateFormula,
  fieldExists,
  flattenDataPaths,
  getArrayChildFields,
  getFieldValue,
  getArrayByPath,
  getRowValue,
  inferFieldsFromSample,
  normalizeFieldPath,
  resolveBinding
} from '__MODULE_PATH__';

const sample = {
  patient: { name: 'Juan Dela Cruz', age: '34' },
  order: { id: 'ORD-0001' },
  results: [{ name: 'HGB', value: '13.2' }]
};

const paths = flattenDataPaths(sample);
const expectedPaths = [
  'patient.name',
  'patient.age',
  'order.id',
  'results[0].name',
  'results[].value'
];
for (const path of expectedPaths) {
if (!paths.includes(path)) {
    throw new Error(`missing path ${path}`);
  }
}
if (!paths.includes('results[]')) {
  throw new Error('array root path missing');
}

const fields = inferFieldsFromSample(sample);
if (!fields.some((field) => field.path === 'patient.name' && field.sample === 'Juan Dela Cruz')) {
  throw new Error('field inference failed');
}
if (getFieldValue(sample, 'results[].value') !== '13.2') {
  throw new Error('array field lookup failed');
}
if (getArrayByPath(sample, 'results').length !== 1) {
  throw new Error('array path lookup failed');
}
if (getRowValue(sample.results[0], 'results[].value', 'results') !== '13.2') {
  throw new Error('row value lookup failed');
}
if (getFieldValue(sample, 'patient.missing') !== undefined) {
  throw new Error('missing path should be undefined');
}
if (normalizeFieldPath('{{ patient.name }}') !== 'patient.name') {
  throw new Error('field path normalization failed');
}
if (!fieldExists({ data: { fields } }, 'patient.name')) {
  throw new Error('field existence check failed');
}
const childFields = getArrayChildFields({ data: { fields } }, 'results');
if (
  childFields.length !== 2 ||
  childFields[0].child_path !== 'name' ||
  childFields[1].child_path !== 'value'
) {
  throw new Error('array child field helper failed');
}

const templateFields = await import('__MODULE_PATH__').then(({ getTemplateFields }) => (
  getTemplateFields({
  bands: [
    {
      id: 'group_header_results',
      type: 'group_header',
      group: { data_path: 'results', field: 'name' }
    },
    { id: 'detail', type: 'detail', repeat: { enabled: true, data_path: 'results' } }
  ],
  data: { sample, fields }
})
));
const virtualPaths = [
  'page.number',
  'page.index',
  'date.today',
  'group.count',
  'page.count',
  'report.count.results',
  'report.sum.results.value'
];
for (const virtualPath of virtualPaths) {
  if (!templateFields.some((field) => field.path === virtualPath)) {
    throw new Error(`missing virtual field ${virtualPath}`);
  }
}
const groupData = { key: 'HGB', field: 'name', rows: sample.results };
if (resolveBinding('group.count', sample, { groupData }) !== 1) {
  throw new Error('group count binding failed');
}
if (resolveBinding('report.sum.results.value', sample) !== 13.2) {
  throw new Error('report sum binding failed');
}
if (resolveBinding('page.total_pages', sample, { totalPages: 3 }) !== 3) {
  throw new Error('page total binding failed');
}
if (resolveBinding('page.index', sample, { pageNumber: 3 }) !== 2) {
  throw new Error('page index binding failed');
}
if (resolveBinding('page.count', sample, { totalPages: 3 }) !== 3) {
  throw new Error('page count binding failed');
}
const formulaContext = {
  rowData: { result: '7.10', unit: '10^9/L', flag: 'H', numeric_value: 7.1 },
  repeatDataPath: 'results',
  groupData,
  pageNumber: 2,
  totalPages: 3
};
if (evaluateFormula("concat(result, ' ', unit)", sample, formulaContext).value !== '7.10 10^9/L') {
  throw new Error('formula concat failed');
}
if (evaluateFormula("if(flag == 'H', 'HIGH', 'NORMAL')", sample, formulaContext).value !== 'HIGH') {
  throw new Error('formula if failed');
}
if (evaluateFormula('number(numeric_value, 2)', sample, formulaContext).value !== '7.10') {
  throw new Error('formula number failed');
}
const pageFormula = evaluateFormula(
  "concat('Page ', page.number, ' of ', page.total_pages)",
  sample,
  formulaContext
);
if (pageFormula.value !== 'Page 2 of 3') {
  throw new Error('formula page binding failed');
}
if (!evaluateFormula("__import__('os')", sample, formulaContext).error) {
  throw new Error('unsafe formula should fail');
}
if (!evaluateCondition("flag == 'H' and numeric_value > 7", sample, formulaContext)) {
  throw new Error('condition and comparison failed');
}
if (evaluateCondition("flag == 'L' or numeric_value < 1", sample, formulaContext)) {
  throw new Error('condition false branch failed');
}
if (evaluateCondition("__import__('os')", sample, formulaContext)) {
  throw new Error('unsafe condition should be false');
}
const conditional = conditionalStyleResult({
  conditions: [
    { enabled: true, condition: "flag == 'H'", style: { color: '#dc2626', bold: true } },
    { enabled: true, condition: 'numeric_value > 7', action: 'hide' }
  ]
}, { color: '#111827', bold: false }, sample, formulaContext);
if (
  conditional.style.color !== '#dc2626' ||
  conditional.style.bold !== true ||
  !conditional.hidden
) {
  throw new Error('conditional style result failed');
}
""".replace("__MODULE_PATH__", module_path)

    result = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=Path(__file__).resolve().parents[1],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr


def test_designer_normalization_and_save_preserve_template_data() -> None:
    objects_module_path = (
        "./packages/slim_report_designer_ui/slim_report_designer_ui/static/js/objects.js"
    )
    api_module_path = "./packages/slim_report_designer_ui/slim_report_designer_ui/static/js/api.js"
    script = """
import { normalizeTemplate } from '__OBJECTS_MODULE_PATH__';
import { previewTemplate, saveTemplate } from '__API_MODULE_PATH__';

const template = normalizeTemplate({
  version: '0.1',
  metadata: { name: 'Repeating' },
  page: {
    width: 595,
    height: 842,
    unit: 'px',
    print: { default_filename: 'Repeating Lab.pdf', pdf_author: 'QA' }
  },
  bands: [{
    id: 'detail',
    type: 'detail',
    repeat: { enabled: true, data_path: 'results', row_height: 24 }
  }],
  objects: [{ id: 'result_test', type: 'field', binding: 'test', band: 'detail' }],
  data: { sample: { results: [{ test: 'WBC', result: '7.10' }] } },
  assets: []
});

const hasResultsField = template.data.fields.some((field) => field.path === 'results[].test');
if (!template.data.sample.results || !hasResultsField) {
  throw new Error('normalizeTemplate did not preserve or infer data metadata');
}
if (
  template.page.print.default_filename !== 'Repeating-Lab.pdf' ||
  template.page.print.pdf_title !== 'Repeating' ||
  template.page.print.pdf_author !== 'QA' ||
  template.page.print.print_background !== true
) {
  throw new Error('normalizeTemplate did not preserve print settings');
}

global.window = {
  location: { search: '' },
  open: () => {}
};
const meta = new Map([
  ['meta[name="slim-report-api-base"]', '/report-designer/api'],
  ['meta[name="slim-report-template-id"]', 'repeating_lab_result'],
  ['meta[name="slim-report-can-save"]', 'true'],
  ['meta[name="slim-report-csrf-header"]', 'X-CSRFToken'],
  ['meta[name="slim-report-csrf-token"]', 'fixture-csrf']
]);
global.document = {
  querySelector: (selector) => meta.has(selector) ? { content: meta.get(selector) } : null
};
global.URL = { createObjectURL: () => 'blob:preview', revokeObjectURL: () => {} };

let savedBody = null;
global.fetch = async (url, options) => {
  if (url !== '/report-designer/api/templates/repeating_lab_result'
      || options.method !== 'POST' || options.headers['X-CSRFToken'] !== 'fixture-csrf') {
    throw new Error('saveTemplate did not use the host runtime configuration');
  }
  savedBody = JSON.parse(options.body);
  return { ok: true, json: async () => ({ ok: true }) };
};
const saved = await saveTemplate(template);
if (!saved.data.sample.results || saved.data.fields.length === 0) {
  throw new Error('saveTemplate replaced current template with partial response');
}
if (!savedBody.data.sample.results) {
  throw new Error('saveTemplate did not post data metadata');
}

let previewBody = null;
global.fetch = async (url, options) => {
  if (url !== '/report-designer/api/preview' || options.method !== 'POST') {
    throw new Error('previewTemplate did not use the configured endpoint');
  }
  previewBody = JSON.parse(options.body);
  return { ok: true, text: async () => '<!doctype html>' };
};
await previewTemplate(template);
if (!previewBody.template.data.sample.results || previewBody.data.results[0].test !== 'WBC') {
  throw new Error('previewTemplate did not post full template and render data');
}
""".replace("__OBJECTS_MODULE_PATH__", objects_module_path).replace(
        "__API_MODULE_PATH__",
        api_module_path,
    )

    result = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=Path(__file__).resolve().parents[1],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr


def test_designer_static_ui_includes_canvas_controls() -> None:
    toolbar_source = (
        Path(__file__).resolve().parents[1]
        / "packages/slim_report_designer_ui/slim_report_designer_ui/static/js/toolbar.js"
    ).read_text(encoding="utf-8")
    index_source = (
        Path(__file__).resolve().parents[1]
        / "packages/slim_report_designer_ui/slim_report_designer_ui/static/index.html"
    ).read_text(encoding="utf-8")

    assert "zoomOut" in toolbar_source
    assert "fitPage" in toolbar_source
    assert "snap_to_grid" in toolbar_source
    assert "show_grid" in toolbar_source
    assert "undo" in toolbar_source
    assert "redo" in toolbar_source
    assert "canvas-zoom-shell" in index_source


def test_designer_static_assets_and_module_imports_exist() -> None:
    static_root = (
        Path(__file__).resolve().parents[1]
        / "packages/slim_report_designer_ui/slim_report_designer_ui/static"
    )
    assert (static_root / "index.html").is_file()
    assert (static_root / "css/designer.css").is_file()
    assert (static_root / "js/designer.js").is_file()

    for module_path in (static_root / "js").glob("*.js"):
        source = module_path.read_text(encoding="utf-8")
        for match in re.finditer(r'from\s+["\'](\./[^"\']+)["\']', source):
            imported = (module_path.parent / match.group(1)).resolve()
            assert imported.is_file(), f"{module_path.name} imports missing {match.group(1)}"


def test_designer_static_ui_locks_body_scroll_to_internal_panes() -> None:
    css_source = (
        Path(__file__).resolve().parents[1]
        / "packages/slim_report_designer_ui/slim_report_designer_ui/static/css/designer.css"
    ).read_text(encoding="utf-8")

    assert "html,\nbody" in css_source
    assert "overflow: hidden;" in css_source
    assert "height: 100dvh;" in css_source
    assert "max-height: 100dvh;" in css_source
    assert "grid-template-rows: 44px minmax(0, 1fr) 30px;" in css_source
    assert "overflow-y: auto;" in css_source
    assert ".canvas-scroller" in css_source


def test_designer_export_uses_backend_content_disposition_filename() -> None:
    api_module_path = "./packages/slim_report_designer_ui/slim_report_designer_ui/static/js/api.js"
    script = """
import { exportPdf } from '__API_MODULE_PATH__';

let downloaded = '';
global.window = {
  location: { search: '' }
};
global.URL = { createObjectURL: () => 'blob:pdf', revokeObjectURL: () => {} };
const meta = new Map([
  ['meta[name="slim-report-api-base"]', '/report-designer/api'],
  ['meta[name="slim-report-template-id"]', 'lab']
]);
global.document = {
  querySelector: (selector) => meta.has(selector) ? { content: meta.get(selector) } : null,
  createElement: () => ({
    href: '',
    download: '',
    click() { downloaded = this.download; }
  })
};
global.fetch = async (url, options) => {
  if (url !== '/report-designer/api/export/pdf' || options.method !== 'POST') {
    throw new Error('exportPdf did not use the configured endpoint');
  }
  return {
    ok: true,
    headers: {
      get: (name) => name === 'content-disposition'
        ? 'attachment; filename="CBC: Result.pdf"'
        : ''
    },
    blob: async () => new Blob(['pdf'], { type: 'application/pdf' })
  };
};

await exportPdf({
  version: '0.1',
  metadata: { title: 'Fallback' },
  page: { width: 595, height: 842, unit: 'px' },
  bands: [],
  objects: [{ id: 'title', type: 'text', text: 'Report' }],
  assets: []
});
if (downloaded !== 'CBC-Result.pdf') {
  throw new Error(`download filename mismatch: ${downloaded}`);
}
""".replace("__API_MODULE_PATH__", api_module_path)

    result = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=Path(__file__).resolve().parents[1],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr


def test_designer_exposes_undo_redo_history_hooks() -> None:
    designer_source = (
        Path(__file__).resolve().parents[1]
        / "packages/slim_report_designer_ui/slim_report_designer_ui/static/js/designer.js"
    ).read_text(encoding="utf-8")
    canvas_source = (
        Path(__file__).resolve().parents[1]
        / "packages/slim_report_designer_ui/slim_report_designer_ui/static/js/canvas.js"
    ).read_text(encoding="utf-8")
    icons_source = (
        Path(__file__).resolve().parents[1]
        / "packages/slim_report_designer_ui/slim_report_designer_ui/static/js/icons.js"
    ).read_text(encoding="utf-8")

    assert "undoStack" in designer_source
    assert "redoStack" in designer_source
    assert "function undo()" in designer_source
    assert "function redo()" in designer_source
    assert "ctrlKey || event.metaKey" in designer_source
    assert "onCaptureHistory" in canvas_source
    assert "onCommitHistory" in canvas_source
    assert "undo:" in icons_source
    assert "redo:" in icons_source


def test_designer_exposes_multi_select_layout_tools() -> None:
    designer_source = (
        Path(__file__).resolve().parents[1]
        / "packages/slim_report_designer_ui/slim_report_designer_ui/static/js/designer.js"
    ).read_text(encoding="utf-8")
    canvas_source = (
        Path(__file__).resolve().parents[1]
        / "packages/slim_report_designer_ui/slim_report_designer_ui/static/js/canvas.js"
    ).read_text(encoding="utf-8")
    toolbar_source = (
        Path(__file__).resolve().parents[1]
        / "packages/slim_report_designer_ui/slim_report_designer_ui/static/js/toolbar.js"
    ).read_text(encoding="utf-8")
    inspector_source = (
        Path(__file__).resolve().parents[1]
        / "packages/slim_report_designer_ui/slim_report_designer_ui/static/js/inspector.js"
    ).read_text(encoding="utf-8")

    for token in [
        "selectedIds",
        "primarySelectedId",
        "alignSelected",
        "distributeSelected",
        "reorderSelected",
        "setLockedSelected",
    ]:
        assert token in designer_source

    assert "selection-bounds" in canvas_source
    assert "primary-selected" in canvas_source
    assert "lock-indicator" in canvas_source
    assert "movingObjects" in canvas_source
    assert "renderMultiSelectionInspector" in inspector_source
    assert "data-inspector-command" in inspector_source
    assert "alignLeft" in toolbar_source
    assert "distributeHorizontal" in toolbar_source
    assert "bringToFront" in toolbar_source
    assert "lockSelected" in toolbar_source


def test_inspector_live_input_preserves_focus() -> None:
    inspector_source = (
        Path(__file__).resolve().parents[1]
        / "packages/slim_report_designer_ui/slim_report_designer_ui/static/js/inspector.js"
    ).read_text(encoding="utf-8")
    designer_source = (
        Path(__file__).resolve().parents[1]
        / "packages/slim_report_designer_ui/slim_report_designer_ui/static/js/designer.js"
    ).read_text(encoding="utf-8")

    assert "preserveInspector" in inspector_source
    assert "shouldPreserveInspectorFocus" in inspector_source
    assert "options.preserveInspector" in designer_source
    assert "inspector.render();" in designer_source


def test_designer_object_style_defaults_and_explicit_values() -> None:
    module_path = "./packages/slim_report_designer_ui/slim_report_designer_ui/static/js/objects.js"
    script = """
import { normalizeObject, objectStyle, setObjectStyleValue } from '__MODULE_PATH__';

const text = normalizeObject({ id: 'title', type: 'text', text: 'Hello' });
const defaults = objectStyle(text);
if (defaults.font_family !== 'Arial' || defaults.color !== '#111827') {
  throw new Error('text defaults missing');
}
if (defaults.vertical_align !== 'top') {
  throw new Error('vertical alignment default missing');
}
if (text.style && text.style.color) {
  throw new Error('defaults should not be written as explicit style');
}

setObjectStyleValue(text, 'color', '#ff0000');
setObjectStyleValue(text, 'vertical_align', 'middle');
const styled = objectStyle(text);
if (styled.color !== '#ff0000' || text.properties.style.color !== '#ff0000') {
  throw new Error('explicit style was not preserved');
}
if (styled.vertical_align !== 'middle') {
  throw new Error('vertical alignment style was not preserved');
}

const line = normalizeObject({
  id: 'rule',
  type: 'line',
  style: { stroke_color: '#123456', stroke_width: 3 }
});
const lineStyle = objectStyle(line);
if (lineStyle.stroke_color !== '#123456' || lineStyle.stroke_width !== 3) {
  throw new Error('line style was not preserved');
}

const locked = normalizeObject({
  id: 'locked_title',
  type: 'text',
  locked: true,
  text: 'Locked'
});
if (!locked.locked || locked.properties.locked !== true) {
  throw new Error('locked state was not preserved');
}
""".replace("__MODULE_PATH__", module_path)

    result = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=Path(__file__).resolve().parents[1],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr


def test_designer_conditions_roundtrip_and_evaluate_safely() -> None:
    objects_module_path = (
        "./packages/slim_report_designer_ui/slim_report_designer_ui/static/js/objects.js"
    )
    data_module_path = (
        "./packages/slim_report_designer_ui/slim_report_designer_ui/static/js/data_fields.js"
    )
    script = """
import {
  addObjectCondition,
  normalizeObject,
  objectStyle,
  setObjectConditionValue
} from '__OBJECTS_MODULE_PATH__';
import { conditionalStyleResult, evaluateCondition } from '__DATA_MODULE_PATH__';

const object = normalizeObject({
  id: 'row_result',
  type: 'field',
  binding: 'result',
  style: { color: '#111827' },
  conditions: [{
    id: 'high',
    enabled: true,
    condition: "flag == 'H'",
    style: { color: '#dc2626', bold: true }
  }]
});

if (!object.conditions || object.properties.conditions[0].id !== 'high') {
  throw new Error('conditions were not normalized');
}
const high = conditionalStyleResult(object, objectStyle(object), {
  results: [{ result: '12.4', flag: 'H', numeric_value: 12.4 }]
}, {
  rowData: { result: '12.4', flag: 'H', numeric_value: 12.4 },
  repeatDataPath: 'results'
});
if (high.style.color !== '#dc2626' || high.style.bold !== true || high.hidden) {
  throw new Error('conditional style was not applied');
}
if (!evaluateCondition("numeric_value > 10 and flag == 'H'", {}, {
  rowData: { numeric_value: 12.4, flag: 'H' },
  repeatDataPath: 'results'
})) {
  throw new Error('condition evaluator failed');
}
if (evaluateCondition("__import__('os')", {}, {})) {
  throw new Error('unsafe condition should be false');
}

addObjectCondition(object);
setObjectConditionValue(object, 1, 'condition', "result == ''");
setObjectConditionValue(object, 1, 'action', 'hide');
const hidden = conditionalStyleResult(object, objectStyle(object), {}, {
  rowData: { result: '', flag: 'N' },
  repeatDataPath: 'results'
});
if (!hidden.hidden) {
  throw new Error('hide action was not detected');
}
""".replace("__OBJECTS_MODULE_PATH__", objects_module_path).replace(
        "__DATA_MODULE_PATH__", data_module_path
    )

    result = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=Path(__file__).resolve().parents[1],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr


def test_designer_page_and_image_defaults_roundtrip() -> None:
    module_path = "./packages/slim_report_designer_ui/slim_report_designer_ui/static/js/objects.js"
    script = """
import {
  createObject,
  normalizeTemplate,
  objectStyle,
  setPageOrientation,
  setPageSize,
  setPageUnit
} from '__MODULE_PATH__';

const template = normalizeTemplate({
  metadata: { name: 'Page Test' },
  page: { size: 'Letter', orientation: 'portrait' },
  objects: [
    {
      id: 'logo',
      type: 'image',
      x: 10,
      y: 20,
      width: 120,
      height: 80,
      src: 'data:image/png;base64,abc',
      style: { object_fit: 'cover', opacity: 0.5 }
    }
  ]
});
if (template.page.unit !== 'px' || template.page.background_color !== '#ffffff') {
  throw new Error('page defaults missing');
}
if (template.objects[0].src !== 'data:image/png;base64,abc') {
  throw new Error('image src was not preserved');
}
if (objectStyle(template.objects[0]).object_fit !== 'cover') {
  throw new Error('image style was not preserved');
}

setPageUnit(template, 'mm');
setPageSize(template, 'A4');
if (template.page.width !== 210 || template.page.height !== 297) {
  throw new Error('A4 mm dimensions were not applied');
}
setPageOrientation(template, 'landscape');
if (template.page.width !== 297 || template.page.height !== 210) {
  throw new Error('landscape dimensions were not applied');
}

const created = createObject('image', template);
if (created.type !== 'image' || created.width !== 120 || created.height !== 80) {
  throw new Error('image defaults invalid');
}
if (objectStyle(created).object_fit !== 'contain') {
  throw new Error('image default style invalid');
}
""".replace("__MODULE_PATH__", module_path)

    result = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=Path(__file__).resolve().parents[1],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr


def test_designer_table_defaults_and_column_generation() -> None:
    module_path = "./packages/slim_report_designer_ui/slim_report_designer_ui/static/js/objects.js"
    script = """
import { createObject, generateTableColumns, normalizeTemplate } from '__MODULE_PATH__';

const template = normalizeTemplate({
  metadata: { name: 'Table Test' },
  page: { width: 595, height: 842, unit: 'px' },
  objects: [],
  bands: [{ id: 'detail', type: 'detail', y: 0, height: 842 }],
  data: {
    sample: { results: [{ test: 'WBC', result: '7.10', unit: '10^9/L' }] }
  },
  assets: []
});

const table = createObject('table', template);
if (table.type !== 'table' || table.width !== 500 || table.height !== 220) {
  throw new Error('table defaults invalid');
}
if (table.data_path !== 'results') {
  throw new Error('table did not select first array data path');
}
if (table.autoHeight !== true || table.properties.autoHeight !== true) {
  throw new Error('table auto height default invalid');
}
if (!table.columns.some((column) => column.binding === 'test')) {
  throw new Error('table columns were not inferred');
}
table.columns = [];
table.properties.columns = [];
generateTableColumns(template, table);
if (table.columns.length < 3 || table.columns[1].binding !== 'result') {
  throw new Error('table column generation failed');
}
""".replace("__MODULE_PATH__", module_path)

    result = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=Path(__file__).resolve().parents[1],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr


def test_designer_advanced_table_aliases_presets_and_column_edits() -> None:
    module_path = "./packages/slim_report_designer_ui/slim_report_designer_ui/static/js/objects.js"
    script = """
import {
  applyTablePreset,
  moveTableColumn,
  normalizeTemplate,
  setTableColumnValue,
  setTableGridValue
} from '__MODULE_PATH__';

const template = normalizeTemplate({
  metadata: { name: 'Advanced Table Test' },
  page: { width: 595, height: 842, unit: 'px' },
  objects: [{
    id: 'results_table',
    type: 'table',
    dataSource: 'results',
    autoHeight: true,
    showHeader: true,
    headerHeight: 24,
    rowHeight: 22,
    headerStyle: { fontSize: 9, fontWeight: 'bold' },
    bodyStyle: { fontSize: 9 },
    grid: { showHorizontal: true },
    columns: [
      { id: 'test_name', title: 'Test', field: 'test_name', width: 150 },
      { id: 'result', title: 'Result', field: 'result', width: 90, fontWeight: 'bold' }
    ]
  }],
  bands: [{ id: 'detail', type: 'detail', y: 0, height: 842 }],
  data: {
    sample: {
      results: [{ test_name: 'Hemoglobin', result: '180', flag: 'HIGH' }]
    }
  },
  assets: []
});

const table = template.objects[0];
if (table.data_path !== 'results' || table.dataSource !== 'results') {
  throw new Error('table dataSource alias was not normalized');
}
if (table.autoHeight !== true || table.properties.autoHeight !== true) {
  throw new Error('table autoHeight alias was not normalized');
}
if (table.columns[0].label !== 'Test' || table.columns[0].binding !== 'test_name') {
  throw new Error('table column title/field aliases were not normalized');
}
if (table.header.font_size !== 9 || !table.header.bold || table.headerHeight !== 24) {
  throw new Error('table header aliases were not normalized');
}
if (table.row.font_size !== 9 || table.rowHeight !== 22) {
  throw new Error('table body aliases were not normalized');
}
if (!table.grid.show_horizontal) {
  throw new Error('table grid alias was not normalized');
}

setTableColumnValue(table, 0, 'binding', 'result');
if (table.columns[0].binding !== 'result' || table.columns[0].field !== 'result') {
  throw new Error('table column binding edit failed');
}
setTableColumnValue(table, 0, 'font_size', 8);
setTableColumnValue(table, 0, 'bold', true);
setTableColumnValue(table, 0, 'wrap', true);
if (table.columns[0].font_size !== 8 || !table.columns[0].bold || !table.columns[0].wrap) {
  throw new Error('table column style edit failed');
}
moveTableColumn(table, 0, 1);
if (table.columns[1].binding !== 'result') {
  throw new Error('table column move failed');
}
setTableGridValue(table, 'show_vertical', true);
if (!table.grid.show_vertical || !table.properties.grid.show_vertical) {
  throw new Error('table grid edit failed');
}

applyTablePreset(table, 'hematology_right');
if (table.data_path !== 'right_results' || table.columns[0].binding !== 'test_name') {
  throw new Error('table preset did not apply data path or columns');
}
if (!table.conditionalFormatting.some((rule) => rule.when === "flag == 'HIGH'")) {
  throw new Error('table preset did not include conditional formatting');
}
if (table.sectionStyle.background_color !== '#ecfdf5') {
  throw new Error('table preset did not include section styling');
}
""".replace("__MODULE_PATH__", module_path)

    result = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=Path(__file__).resolve().parents[1],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr


def test_designer_barcode_and_qrcode_defaults() -> None:
    module_path = "./packages/slim_report_designer_ui/slim_report_designer_ui/static/js/objects.js"
    script = """
import { createObject, normalizeTemplate, objectStyle } from '__MODULE_PATH__';

const template = normalizeTemplate({
  metadata: { name: 'Barcode Test' },
  page: { width: 595, height: 842, unit: 'px' },
  objects: [],
  bands: [{ id: 'detail', type: 'detail', y: 0, height: 842 }],
  data: {
    fields: [
      { path: 'patient.name', label: 'Patient Name', type: 'string' },
      { path: 'order.id', label: 'Order ID', type: 'string' }
    ],
    sample: { order: { id: 'ORDER-1001' } }
  },
  assets: []
});

const barcode = createObject('barcode', template);
if (barcode.type !== 'barcode' || barcode.width !== 160 || barcode.height !== 48) {
  throw new Error('barcode defaults invalid');
}
if (barcode.binding !== 'order.id' || barcode.format !== 'code128' || !barcode.show_text) {
  throw new Error('barcode binding or settings invalid');
}
if (objectStyle(barcode).foreground_color !== '#111827') {
  throw new Error('barcode style invalid');
}

const qrcode = createObject('qrcode', template);
if (qrcode.type !== 'qrcode' || qrcode.width !== 80 || qrcode.height !== 80) {
  throw new Error('qrcode defaults invalid');
}
if (qrcode.binding !== 'order.id' || qrcode.error_correction !== 'M') {
  throw new Error('qrcode binding or settings invalid');
}
if (objectStyle(qrcode).background_color !== '#ffffff') {
  throw new Error('qrcode style invalid');
}
""".replace("__MODULE_PATH__", module_path)

    result = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=Path(__file__).resolve().parents[1],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr


def test_designer_qrcode_preview_uses_centered_square_content() -> None:
    source = (
        Path(__file__).resolve().parents[1]
        / "packages/slim_report_designer_ui/slim_report_designer_ui/static/js/canvas.js"
    ).read_text(encoding="utf-8")
    css = (
        Path(__file__).resolve().parents[1]
        / "packages/slim_report_designer_ui/slim_report_designer_ui/static/css/designer.css"
    ).read_text(encoding="utf-8")

    assert "const qrSize = Math.max(Math.min(Number(object.width)" in source
    assert "const qrX = Math.max(((Number(object.width)" in source
    assert "const qrY = Math.max(((Number(object.height)" in source
    assert "appendQrSvg(wrapper" in source
    assert ".qrcode-preview {\n  position: relative;" in css
    assert ".qrcode-grid {\n  position: absolute;" in css
    qrcode_css = css[css.index(".qrcode-grid {") : css.index(".inspector-form {")]
    assert "background-image:" not in qrcode_css


def test_designer_add_group_bands_preserves_group_metadata() -> None:
    module_path = "./packages/slim_report_designer_ui/slim_report_designer_ui/static/js/objects.js"
    script = """
import {
  addGroupBands,
  getGroupField,
  normalizeTemplate,
  setBandGroupValue
} from '__MODULE_PATH__';

const template = normalizeTemplate({
  metadata: { name: 'Grouped' },
  page: { width: 595, height: 842, unit: 'px' },
  objects: [],
  bands: [
    { id: 'page_header', type: 'page_header', y: 0, height: 100 },
    {
      id: 'detail',
      type: 'detail',
      y: 100,
      height: 680,
      repeat: { enabled: true, data_path: 'results', row_height: 24 }
    },
    { id: 'page_footer', type: 'page_footer', y: 780, height: 62 }
  ],
  data: {
    sample: { results: [{ section: 'HEMATOLOGY', test: 'WBC' }] }
  },
  assets: []
});

const header = addGroupBands(template);
if (!header || header.type !== 'group_header') {
  throw new Error('group header was not created');
}
if (!template.bands.some((band) => band.type === 'group_footer')) {
  throw new Error('group footer was not created');
}
if (getGroupField(template) !== 'section') {
  throw new Error('group field was not inferred');
}
setBandGroupValue(template, header.id, 'sort', 'desc');
if (header.group.sort !== 'desc') {
  throw new Error('group sort was not preserved');
}
const normalized = normalizeTemplate(template);
if (normalized.bands.find((band) => band.type === 'group_header').group.sort !== 'desc') {
  throw new Error('group metadata did not normalize');
}
""".replace("__MODULE_PATH__", module_path)

    result = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=Path(__file__).resolve().parents[1],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr


def test_designer_band_helpers_normalize_and_clamp_objects() -> None:
    module_path = "./packages/slim_report_designer_ui/slim_report_designer_ui/static/js/objects.js"
    script = """
import {
  assignObjectBand,
  clampObjectToBand,
  createDefaultTemplate,
  normalizeTemplate,
  setBandValue,
  setObjectBand
} from '__MODULE_PATH__';

const oldTemplate = normalizeTemplate({
  metadata: { name: 'Old' },
  page: { width: 500, height: 700, unit: 'px' },
  objects: [{ id: 'title', type: 'text', y: 20, width: 100, height: 20 }],
  bands: []
});
if (oldTemplate.bands.length !== 1 || oldTemplate.bands[0].id !== 'detail') {
  throw new Error('old template did not receive compatibility detail band');
}
if (oldTemplate.objects[0].band !== 'detail') {
  throw new Error('old object did not default to detail band');
}

const blank = createDefaultTemplate();
if (blank.bands.length !== 3 || blank.bands[0].id !== 'page_header') {
  throw new Error('blank template did not receive default report bands');
}
const object = {
  id: 'footer_text',
  type: 'text',
  x: 10,
  y: 0,
  width: 100,
  height: 20,
  properties: {}
};
assignObjectBand(blank, object, 'page_footer');
clampObjectToBand(blank, object);
if (object.band !== 'page_footer' || object.y < blank.bands[2].y) {
  throw new Error('object was not clamped into footer band');
}
setObjectBand(blank, object, 'page_header');
if (object.band !== 'page_header' || object.y >= blank.bands[1].y) {
  throw new Error('object band change did not clamp into header');
}
setBandValue(blank, 'page_header', 'height', 120);
const expectedFooterY = blank.bands[0].height + blank.bands[1].height;
if (blank.bands[1].y !== 120 || blank.bands[2].y !== expectedFooterY) {
  throw new Error('band layout was not recalculated');
}
""".replace("__MODULE_PATH__", module_path)

    result = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=Path(__file__).resolve().parents[1],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr


def test_designer_drag_delta_uses_live_object_band_for_header_objects() -> None:
    canvas_module_path = (
        "./packages/slim_report_designer_ui/slim_report_designer_ui/static/js/canvas.js"
    )
    objects_module_path = (
        "./packages/slim_report_designer_ui/slim_report_designer_ui/static/js/objects.js"
    )
    script = """
import { constrainedGroupDelta } from '__CANVAS_MODULE_PATH__';
import { normalizeTemplate } from '__OBJECTS_MODULE_PATH__';

const template = normalizeTemplate({
  metadata: { name: 'Bands' },
  page: { width: 595, height: 842, unit: 'px' },
  bands: [
    { id: 'page_header', type: 'page_header', y: 0, height: 100 },
    { id: 'group_header_results', type: 'group_header', y: 100, height: 32 },
    { id: 'detail', type: 'detail', y: 132, height: 648 },
    { id: 'page_footer', type: 'page_footer', y: 780, height: 62 }
  ],
  objects: [
    {
      id: 'title',
      type: 'text',
      x: 40,
      y: 30,
      width: 240,
      height: 28,
      band: 'page_header',
      properties: { band: 'page_header' }
    },
    {
      id: 'group_name',
      type: 'field',
      x: 40,
      y: 106,
      width: 240,
      height: 20,
      band: 'group_header_results',
      properties: { band: 'group_header_results' }
    }
  ],
  assets: []
});

const headerSnapshot = { id: 'title', x: 40, y: 30, width: 240, height: 28 };
const headerDelta = constrainedGroupDelta([headerSnapshot], 0, 5, template);
if (headerDelta.dy !== 5) {
  throw new Error(`page header drag was constrained as ${headerDelta.dy}`);
}

const groupSnapshot = { id: 'group_name', x: 40, y: 106, width: 240, height: 20 };
const groupDelta = constrainedGroupDelta([groupSnapshot], 0, 3, template);
if (groupDelta.dy !== 3) {
  throw new Error(`group header drag was constrained as ${groupDelta.dy}`);
}

const cappedGroupDelta = constrainedGroupDelta([groupSnapshot], 0, 20, template);
if (cappedGroupDelta.dy !== 6) {
  throw new Error(`group header bottom clamp failed: ${cappedGroupDelta.dy}`);
}
""".replace("__CANVAS_MODULE_PATH__", canvas_module_path).replace(
        "__OBJECTS_MODULE_PATH__",
        objects_module_path,
    )

    result = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=Path(__file__).resolve().parents[1],
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
