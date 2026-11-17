# rules-ui — plan

FEAT-22, 2026-11-10. Segment `rules-ui` of [`name-replacements`](../overview.md). No research item
(the segment follows an existing pattern). Builds against the model fixed in
[`../rules-engine/plan.md`](../rules-engine/plan.md) (cited as *engine plan*; its research findings
as R1–R12).

## Status

Implemented (FEAT-27, 2026-11-17). Draft → Approved → Implemented.

## Current state

How `NamingConvention` is managed today — the pattern this segment copies:

- **Forms** (`netbox_naming/forms.py`): `NamingConventionForm(PrimaryModelForm)` with `FieldSet`s
  and a `Meta.fields` tuple; `NamingConventionFilterForm(PrimaryModelFilterSetForm)` (`q`,
  `filter_id`, `tag`, ownership fieldset); `NamingConventionImportForm(PrimaryModelImportForm)`.
- **Table** (`netbox_naming/tables.py`): `NamingConventionTable(PrimaryModelTable)`, `name` linkified,
  `TagColumn`, `default_columns`.
- **Views** (`netbox_naming/views.py`): list, detail, add/edit, delete, bulk import, bulk delete,
  each registered with `register_model_view`. The list view declares
  `actions = (AddObject, BulkImport, BulkExport, BulkDelete)`. The detail page is a declarative
  `layout.SimpleLayout` of an `ObjectAttributesPanel` subclass, `TagsPanel`, `CommentsPanel`.
- **URLs** (`netbox_naming/urls.py`): two `get_model_urls` includes (list-level and `<int:pk>/`).
- **Navigation** (`netbox_naming/navigation.py`): `conventions_item` (with an Add button) in the
  "Conventions" group of the "Naming" `PluginMenu`.
- **REST API** (`netbox_naming/api/`): `NamingConventionSerializer(PrimaryModelSerializer)` with
  `brief_fields`, `NamingConventionViewSet(NetBoxModelViewSet)`, `NetBoxRouter` registration.
- **Filterset** (`netbox_naming/filtersets.py`): `@register_filterset`
  `NamingConventionFilterSet(PrimaryModelFilterSet)` with a `search` method for `q`.
- **Search** (`netbox_naming/search.py`): `@register_search` `NamingConventionIndex`.
- **Template** (`netbox_naming/templates/netbox_naming/namingconvention.html`): one line,
  `{% extends 'generic/object.html' %}`, so `ObjectView` finds `<app>/<model>.html`.

## Decision

**Extend** — copy the `NamingConvention` pattern for `NameReplacement`. Every building block exists:
the NetBox generic views, forms, tables, serializer, viewset and filterset bases above, plus NetBox's
own array helpers (`utilities.forms.widgets.ArrayWidget`, `netbox.tables.columns.ArrayColumn`,
`netbox.ui.attrs.ArrayAttr`). Nothing needs refactoring first, and nothing is replaced. No `adr`
sequence is configured, so this section is the decision record.

- **Several sources in one form:** the engine plan stores them as one `sources` ArrayField per
  replacement, so the form edits that array as a textarea, **one source per line**. Lines rather
  than commas: a source may contain a comma, and a list reads clearly.
- **Showing which rules fired** (engine plan open question 5, handed here): **not built.** Not asked
  for; the Generate page and the convention's sample values already show the replaced result.
- **No bulk edit**, as for conventions: the fields are per-rule.
- No re-segmentation: [overview.md § Contracts](../overview.md#contracts) and the engine plan's
  Contracts hold as written.

## Design

### Form (`forms.py`)

- `NameReplacementForm(PrimaryModelForm)`, `Meta.fields = ("sources", "replacement",
  "description", "owner", "comments", "tags")`, one `FieldSet("sources", "replacement",
  "description", "owner", "tags", name="Replacement")`.
- `sources = SimpleArrayField(forms.CharField(), delimiter="\n", widget=ArrayWidget)`, help text
  "One per line; each is replaced wherever it appears in a token value." `ArrayWidget` renders the
  saved list back one per line.
- `clean_sources` drops blank lines (a trailing newline, a `\r` from `\r\n`) before the model sees
  them. All other validation — non-empty, no duplicate within the row, no case-insensitive clash
  with another row — stays in the model's `clean()` (engine plan Contracts), which the form and the
  API both run.

### Filter and import forms (`forms.py`)

- `NameReplacementFilterForm(PrimaryModelFilterSetForm)`: `FieldSet("q", "filter_id", "tag")`, an
  ownership fieldset as for conventions, `tag = TagFilterField(model)`.
- `NameReplacementImportForm(PrimaryModelImportForm)` with the same `Meta.fields`. `sources` keeps
  the default `SimpleArrayField` (comma delimiter), so a CSV row is
  `"isaciil1,isaciig",isac-ii`.

### Table (`tables.py`)

`NameReplacementTable(PrimaryModelTable)`: `replacement` linkified, `sources = columns.ArrayColumn()`,
`TagColumn` pointing at the replacement list. Fields: `pk, id, replacement, sources, description,
owner, comments, tags, created, last_updated`; default `pk, replacement, sources, description`.

### Views, template, URLs (`views.py`, `templates/`, `urls.py`)

- List (`actions = (AddObject, BulkImport, BulkExport, BulkDelete)`), detail, add/edit, delete, bulk
  import, bulk delete — each a copy of the convention view with the new form/filterset/table.
- Detail layout: `NameReplacementPanel(ObjectAttributesPanel)` with `sources = attrs.ArrayAttr(
  "sources")`, `replacement = attrs.TextAttr("replacement")`, `description`; right: `TagsPanel`;
  bottom: `CommentsPanel`.
- `templates/netbox_naming/namereplacement.html`: `{% extends 'generic/object.html' %}`.
- URLs: `namereplacement/` and `namereplacement/<int:pk>/` via `get_model_urls`.

### Navigation (`navigation.py`)

`replacements_item` "Name Replacements" with an Add button, permissions
`netbox_naming.view_namereplacement` / `add_namereplacement`, after `conventions_item` in the
"Conventions" group.

### REST API (`api/`)

- `NameReplacementSerializer(PrimaryModelSerializer)`: fields `id, url, display_url, display,
  sources, replacement, description, owner, comments, tags, custom_fields, created, last_updated`;
  `brief_fields = ("id", "url", "display", "replacement", "description")`. DRF maps the ArrayField
  to `ListField(CharField)`, so `sources` is a JSON list. Validation runs through the model's
  `clean()` (R9).
- `NameReplacementViewSet(NetBoxModelViewSet)`, registered as `namereplacements`.

### Filterset (`filtersets.py`)

`@register_filterset NameReplacementFilterSet(PrimaryModelFilterSet)`:

- `Meta.fields = ("id", "replacement", "description")`.
- One annotation, `sources_text = Func(F("sources"), Value("\n"), function="array_to_string",
  output_field=CharField())`, because Django has no array `icontains` and Postgres `lower()` does
  not take an array.
- `source = MultiValueCharFilter(method="filter_source")`: rows whose sources contain any given
  value as a substring, case-insensitively (`sources_text__icontains`, OR across values). Substring,
  not exact, because that is how the engine matches.
- `search`: `icontains` on `replacement`, `description` and `sources_text`.

### Search (`search.py`)

`NameReplacementIndex`: `("replacement", 100), ("sources", 100), ("description", 500)`. NetBox
caches the list as `str(list)`; global search is a substring match, so a source still hits.

## Contracts

Consumes, and does not change, [overview.md § Contracts](../overview.md#contracts) and
[rules-engine/plan.md § Contracts](../rules-engine/plan.md#contracts) (the `NameReplacement`
fields, `__str__`, and `clean()` rules).

## Test strategy

All tests run in the `dev/` container (`manage.py test netbox_naming --keepdb`), mirroring the
existing convention tests.

- **`tests/test_api.py`:** NetBox `APIViewTestCases` for `NameReplacement` (list, get, create,
  update, delete, brief); a cross-row source clash returns 400; `sources` round-trips as a list.
- **`tests/test_filtersets.py`:** `BaseFilterSetTestMixin` case — `id`, `replacement`, `source`
  (case-insensitive), `q` over sources, replacement and description.
- **`tests/test_views.py`:** NetBox `ViewTestCases` (get, list, create, edit, delete, bulk import,
  bulk delete) with `form_data = {"sources": "isaciil1\nisaciig", "replacement": "isac-ii"}` and
  `csv_data`; a form with blank lines saves exactly two sources; the menu shows "Name Replacements"
  with `view_namereplacement`.
- **Browser check** (dev NetBox): add `isaciil1` / `isaciig` → `isac-ii` through the UI; edit it and
  see one source per line; with a `{location_slug}-sw##` convention and a Location slug `isaciil1`,
  the Generate page shows `isac-ii-sw01` (needs rules-engine R2).

## Implementation breakdown

Filed as a chain U1 → U2. U1 waits on this Plan item and on rules-engine R1 (model and migration).

### U1. Filterset and REST API

- **Scope:** `NameReplacementFilterSet` in `netbox_naming/filtersets.py`;
  `NameReplacementSerializer` in `netbox_naming/api/serializers.py`; `NameReplacementViewSet` in
  `netbox_naming/api/views.py`; router entry in `netbox_naming/api/urls.py`; tests in
  `tests/test_api.py` and `tests/test_filtersets.py`.
- **Route:** routine (every field and filter is fixed above).
- **Acceptance:** API and filterset tests above pass; full suite green.

### U2. Management UI

- **Scope:** forms in `netbox_naming/forms.py`; `NameReplacementTable` in `netbox_naming/tables.py`;
  views and `NameReplacementPanel` in `netbox_naming/views.py`; routes in `netbox_naming/urls.py`;
  menu item in `netbox_naming/navigation.py`; `NameReplacementIndex` in `netbox_naming/search.py`;
  `netbox_naming/templates/netbox_naming/namereplacement.html`; tests in `tests/test_views.py`. Sets
  this plan's Status to Implemented.
- **Route:** routine.
- **Acceptance:** view tests above pass; the browser check passes; full suite green; Status reads
  Implemented.

## Deviations

- **U1 (FEAT-26): `display_url` left out of `NameReplacementSerializer`.** `display_url` reverses the
  UI detail route `plugins:netbox_naming:namereplacement`, which U2 registers, so with U1 alone every
  serialization raised `ImproperlyConfigured`. U2 must add `"display_url"` back to the serializer's
  `fields` (after `"url"`) once its detail route exists.
- **U2 (FEAT-27): `NameReplacementForm.sources` uses `forms.Textarea`, not `ArrayWidget`.**
  `SimpleArrayField.prepare_value` already joins the list with the delimiter, so `ArrayWidget` joined
  the resulting string again and rendered one character per line. The item field is
  `CharField(required=False)` so blank lines reach `clean_sources` instead of failing per-item
  validation; an all-blank list is still rejected by the model field's blank check.
- **U2: restored `display_url` in `NameReplacementSerializer.fields`**, as the U1 deviation above
  required, and recorded `namereplacement:list_objects_with_permission` (17) in
  `tests/query_counts.json`.
- **U1: query-count baseline.** NetBox's API list test needs a `namereplacement:api_list_objects`
  entry, so U1 also records it in `tests/query_counts.json`.
