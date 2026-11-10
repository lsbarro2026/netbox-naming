# TODO

## Admin

## Open

### FEAT-19 — Numbering controls on the convention form: start, step, padding; show only for Numbered
- **What:** When `kind` = Numbered, the NamingConvention edit form shows numbering controls — **start number**, **step/increment**, **padding** — alongside `counter_scope`; the Numbering fields are hidden for other kinds (and `tail_max_length` only shows for Custom tail).
  1. **Start + step:** new `NamingConvention` columns (e.g. `number_start` default 1, `number_step` default 1; PositiveIntegerField, min 1) + migration. Wire through `NamingConventionForm` (`Meta.fields`, the `FieldSet(... name="Numbering")`, `help_texts`), `NamingConventionImportForm`, the API serializer in `netbox_naming/api/`, the detail panel in `views.py` (`counter_scope = attrs.ChoiceAttr(...)` neighbourhood), and the live-preview view in `views.py` that copies POSTed fields onto an unsaved convention (`convention.counter_scope = data.get(...)`) — otherwise the preview ignores them.
  2. **Engine:** `_Sequence` in `netbox_naming/engine.py` sets `self.next = max(last_value, max(scanned)) + 1` and `take()` steps by 1. Make it hand out numbers on the grid `start + k*step`: first number is `start` when nothing is taken/counted, otherwise the next on-grid number above `max(last_value, scanned)`; skipping a taken number moves by `step`. `NumbersExhausted` still fires at `10**width`. Same logic must reach `_next_free()` in `netbox_naming/generator.py` so the inventory "next free" agrees with allocation.
  3. **Padding (no new column):** the padding is the width of the `#` run in the template (`NumberRun.width`, capped by `MAX_NUMBER_WIDTH = 9` in `netbox_naming/templating.py`). Add a form-only "Padding" number input (like the preview-only `preview_location`/`preview_tail` fields — never saved) initialised from the template's run width; changing it rewrites the `#` run in the template input client-side, and editing the template updates it. The template stays the single source of truth.
  4. **Show/hide by kind:** client-side toggle on the `kind` select (small inline script in the form/widget template; the widget template `netbox_naming/templates/netbox_naming/widgets/template_input.html` already uses htmx for the preview).
- **Why:** numbering today can only be shaped by typing `#`s; there's no way to start at e.g. 100 or count by 10, and irrelevant fields show for every kind.
- **Request:** "Please make it so that when the numbering type is selected, you have controlls for the numbering, e.g. the start number, the padding". Follow-up answers: padding field drives the template's `#` width (no padding column); controls = start number, padding, step, and hide-when-not-numbered.
- **Files:** `netbox_naming/models.py`, `netbox_naming/migrations/` (new migration), `netbox_naming/forms.py`, `netbox_naming/engine.py`, `netbox_naming/generator.py`, `netbox_naming/views.py`, `netbox_naming/api/`, `netbox_naming/widgets.py`, `netbox_naming/templates/netbox_naming/widgets/template_input.html`, `netbox_naming/tests/test_engine.py`, `netbox_naming/tests/test_allocation.py`, `netbox_naming/tests/test_generator.py`, `netbox_naming/tests/test_models.py`.
- **Docs:** `README.md` if it documents template/numbering syntax; `docs/plan/netbox-naming` numbering section (engine.py docstring cites core plan "Numbering and …").
- **Gotchas:**
  - `allocate` spends numbers under `select_for_update` on `NamingCounter`; `last_value` is persisted. Existing conventions must behave identically with defaults start=1, step=1 (migration defaults, no data rewrite).
  - Changing start/step on a convention with an existing counter: assumed the next number is the first on-grid value above the current high-water mark — never reissue below it.
  - `models.clean()` should reject `start >= 10**width` (no number fits) and start/step for non-numbered kinds, mirroring how `tail_max_length` is rejected for non-tail kinds.
  - `tests/query_counts.json` may pin query counts for allocation/preview views — re-check after changes.
- **Acceptance:** `python -m pytest netbox_naming/tests` (or the project's NetBox test runner, assumed) passes with new cases: start=100 → first allocation `...100`; step=10, start=10 with 10 and 20 taken → next 30; preview/inventory next-free matches allocate; defaults reproduce current results. Manual: on the edit form, switching kind to Numbered reveals start/step/padding; setting padding 4 turns `{site}-AP-###` into `{site}-AP-####`; switching to Static hides them.
- **Open questions:** Step semantics with a changed start on an existing counter (assumed: next on-grid value above the high-water mark).
- **Plan:** full.
- **Source:** user request, 2026-11-10.
- **Route:** judgment
