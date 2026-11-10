# TODO

## Admin

## Open
### FEAT-22 — rules-ui: Plan name replacement management UI and API
- **What:** Plan segment `rules-ui` of `name-replacements`. Open plan.md with a short current-state survey of how `NamingConvention` is managed: `NamingConventionForm` (and its filter form) in `netbox_naming/forms.py`, `NamingConventionTable` in `netbox_naming/tables.py`, the convention views in `netbox_naming/views.py`, `netbox_naming/urls.py`, the menu in `netbox_naming/navigation.py`, `NamingConventionSerializer` / `NamingConventionViewSet` in `netbox_naming/api/`, `NamingConventionFilterSet` in `netbox_naming/filtersets.py`, `NamingConventionIndex` in `netbox_naming/search.py`, `netbox_naming/templates/netbox_naming/namingconvention.html`. Give the Extend / Refactor-then-extend / Replace verdict yourself, with a reason (expected: Extend, by copying that pattern for `NameReplacement`). Build against the `NameReplacement` fields fixed in `docs/plan/name-replacements/rules-engine/plan.md` (Contracts). The form must let a user enter several sources for one replacement (`isaciil1`, `isaciig` → `isac-ii`) however that contract stores them. Confirm the verdict or override it with a reason. Write `docs/plan/name-replacements/rules-ui/plan.md` with: Status (Draft → Approved → Implemented) · Decision · Design · Contracts (pointing at overview.md and rules-engine/plan.md, not restating them) · Test strategy · Implementation breakdown (one entry per implementation item: scope, files, route, acceptance) · Deviations (empty). Your `/plan-todo` plan-mode plan is an outline of plan.md with the verdict up front, so my approval of it is the sign-off on extend vs replace; set Status to Approved when I approve. No `adr` sequence is configured, so the decision lives in plan.md's Decision section.
- **Filing the implementation items** (from this item's worktree, after plan.md is written): one `python3 .claude/todo-lock.py add-bulk --chain --commit --file <path>` call, the JSON written with the Write tool. The first item is `"blocked_by"` this Plan item; also gate it on the `rules-engine` implementation item that adds the model and migration (`block <first id> --blocked-by <that id> --commit`), since the UI can't land without the model. Route each item honestly with `/todo`'s table, and give each `- **Docs:** docs/plan/name-replacements/rules-ui/plan.md#<its breakdown section>`. Each implementation body says: plan.md is binding; any departure is recorded under its Deviations section; the last item sets Status to Implemented; the plan docs stay in place and are never deleted or archived.
- **Re-gate Acceptance:** after filing them, run `python3 .claude/todo-lock.py block FEAT-23 --blocked-by <last implementation id> --commit`, before `/finish`. `block` refuses a claimed item, but FEAT-23 can't be claimed: it's gated on this Plan item until this lands.
- **Why:** this segment lets users create and edit replacement rules in the UI and API; planned after `rules-engine`'s plan because the model shape decides the form and serializer.
- **Request:** "they could set a static replacement ... please make it so that you can have two-to-one swaps, e.g. 'isaciil1' and 'isaciig' go to 'isac-ii'."
- **Files:** `docs/plan/name-replacements/rules-ui/plan.md` (new).
- **Docs:** `docs/plan/name-replacements/overview.md`, `docs/plan/name-replacements/rules-engine/plan.md`.
- **Acceptance:** plan.md has every section above with Status Approved; `todo-lock.py summary` shows the implementation chain, its first item gated on this one and on the rules-engine model item; `todo-lock.py show FEAT-23` shows it blocked on the chain's last item.
- **Re-segmentation stop:** if planning shows the segmentation is wrong (segments should merge or split, a new one is needed, or a contract in overview.md must change), write it up in plan.md and stop and surface it to the user before filing anything. Don't re-cut other segments.
- **Out of scope:** writing the implementation itself; the model, migration and replacement logic (segment `rules-engine`); other segments' docs and items.
- **Open questions:** none.
- **Plan:** full.
- **Source:** /todo-expanded, 2026-11-10.
- **Route:** judgment

### FEAT-23 — [BLOCKED: FEAT-27] [BLOCKED: FEAT-25] [BLOCKED: FEAT-22] name-replacements: Acceptance
- **What:** Check `name-replacements` end to end against the original request in `docs/plan/name-replacements/overview.md` ("Request"), once every segment has landed. Turn each clause of the request into an observable check (at least: a location slug `isacii-…` yields device names `isac-ii-…` in preview, allocate and the generator; `isaciil1` and `isaciig` both map to `isac-ii`; a rule can be created and edited in the UI and the REST API); run the test suite, then exercise the feature in the running app. Write the results to `docs/plan/name-replacements/acceptance.md`: each check, pass/fail, and the evidence. File every gap as its own bug through `/plan-todo`'s spin-off protocol (`.claude/skills/plan-todo/todo-planning-reference.md`, "Spinning off work"), not fixed inline.
- **Why:** each segment was verified against its own plan; this checks that together they deliver what was asked.
- **Request:** "Please add a new feature, name replacements".
- **Files:** `docs/plan/name-replacements/acceptance.md` (new).
- **Docs:** `docs/plan/name-replacements/overview.md`, `docs/plan/name-replacements/rules-engine/plan.md`, `docs/plan/name-replacements/rules-ui/plan.md`.
- **Gate:** blocked on every segment's Plan item at filing; each Plan item re-gates this onto its last implementation item, so it's claimable only once all of them have landed.
- **Acceptance:** acceptance.md lists one check per request clause with its result; every failing check has a filed bug id next to it.
- **Out of scope:** fixing the gaps it finds; changing any plan.md.
- **Open questions:** none.
- **Plan:** full.
- **Source:** /todo-expanded, 2026-11-10.
- **Route:** judgment

### FEAT-24 — rules-engine: NameReplacement model and migration
- **What:** Implement breakdown entry R1 of `docs/plan/name-replacements/rules-engine/plan.md`: the `NameReplacement(PrimaryModel)` model in `netbox_naming/models.py` (fields, `Meta.ordering`, `__str__` and `clean()` exactly as plan.md § Contracts fixes them), migration `0003_namereplacement`, and model tests. plan.md is binding; any departure is recorded under its Deviations section. The plan docs stay in place and are never deleted or archived.
- **Why:** the model is the contract `rules-ui` (FEAT-22) builds against, so it lands first and `rules-ui`'s implementation gates on it.
- **Files:** `netbox_naming/models.py`, `netbox_naming/migrations/0003_namereplacement.py` (new), `netbox_naming/tests/test_models.py`.
- **Docs:** docs/plan/name-replacements/rules-engine/plan.md#r1-namereplacement-model-and-migration
- **Gotchas:** generate the migration in the `dev/` container; check `netbox_naming/migrations/` for the latest migration first (0002_numbering_start_step at planning) and depend on it. `sources` is an `ArrayField` (`django.contrib.postgres.fields`).
- **Acceptance:** model tests from plan.md § Test strategy pass; `makemigrations --check` is clean; full suite green.
- **Out of scope:** applying the rules (R2); forms, views, API, navigation (`rules-ui`).
- **Plan:** fast.
- **Route:** routine

### FEAT-25 — [BLOCKED: FEAT-24] rules-engine: apply name replacements when rendering
- **What:** Implement breakdown entry R2 of `docs/plan/name-replacements/rules-engine/plan.md`: `compile_replacements` in `netbox_naming/templating.py`, `_load_replacements` and threading the replace function through `preview`/`allocate`/`_generate`/`_nested`/`_render` in `netbox_naming/engine.py`, and `_shape` in `netbox_naming/preview.py`, as plan.md § Design describes. plan.md is binding; any departure is recorded under its Deviations section. This is the last item of the segment: set plan.md's Status to Implemented. The plan docs stay in place and are never deleted or archived.
- **Why:** delivers the request: `isacii`-style slugs (and many-to-one sources like `isaciil1`, `isaciig`) become `isac-ii` in every generated name and asset tag.
- **Files:** `netbox_naming/templating.py`, `netbox_naming/engine.py`, `netbox_naming/preview.py`, `netbox_naming/tests/test_templating.py`, `netbox_naming/tests/test_engine.py`, `netbox_naming/tests/test_preview.py`, `netbox_naming/tests/test_generator.py`, `docs/plan/name-replacements/rules-engine/plan.md`.
- **Docs:** docs/plan/name-replacements/rules-engine/plan.md#r2-apply-replacements-when-rendering
- **Gotchas:** `{tail}`, `{name}` and `{asset_tag}` are never replaced; literals are never replaced; counter, scan, length and uniqueness code stays unchanged. Keep `templating.py` DB-free.
- **Acceptance:** the templating, engine, preview and generator tests from plan.md § Test strategy pass; the browser check passes; full suite green; plan.md Status reads Implemented.
- **Out of scope:** management UI and API (`rules-ui`, FEAT-22); renaming existing devices.
- **Plan:** full.
- **Route:** judgment

### FEAT-26 — [BLOCKED: FEAT-24] [BLOCKED: FEAT-22] rules-ui: NameReplacement filterset and REST API
- **What:** Implement breakdown entry U1 of `docs/plan/name-replacements/rules-ui/plan.md`: `NameReplacementFilterSet` (`sources_text` annotation, `source` filter, `search`), `NameReplacementSerializer`, `NameReplacementViewSet` and its `namereplacements` router entry, exactly as plan.md § Design fixes them, with the API and filterset tests from § Test strategy. plan.md is binding; any departure is recorded under its Deviations section. The plan docs stay in place and are never deleted or archived.
- **Why:** lets replacement rules be managed over the REST API and gives the UI's list view its filterset.
- **Files:** `netbox_naming/filtersets.py`, `netbox_naming/api/serializers.py`, `netbox_naming/api/views.py`, `netbox_naming/api/urls.py`, `netbox_naming/tests/test_api.py`, `netbox_naming/tests/test_filtersets.py`.
- **Docs:** docs/plan/name-replacements/rules-ui/plan.md#u1-filterset-and-rest-api
- **Gotchas:** needs the `NameReplacement` model and migration from FEAT-24; validation lives in the model's `clean()`, don't duplicate it in the serializer.
- **Acceptance:** API and filterset tests from plan.md pass; full suite green.
- **Out of scope:** forms, table, views, navigation, search (U2); the model and engine (`rules-engine`).
- **Plan:** full.
- **Route:** routine

### FEAT-27 — [BLOCKED: FEAT-26] rules-ui: NameReplacement management UI
- **What:** Implement breakdown entry U2 of `docs/plan/name-replacements/rules-ui/plan.md`: `NameReplacementForm` (one source per line, `clean_sources` drops blank lines), filter and import forms, `NameReplacementTable`, the list/detail/edit/delete/bulk import/bulk delete views with `NameReplacementPanel`, `namereplacement.html`, URLs, the "Name Replacements" menu item and `NameReplacementIndex`, exactly as plan.md § Design fixes them, with the view tests and browser check from § Test strategy. plan.md is binding; any departure is recorded under its Deviations section. This is the segment's last item: set plan.md's Status to Implemented. The plan docs stay in place and are never deleted or archived.
- **Why:** lets users create and edit replacement rules, including two-to-one swaps (`isaciil1`, `isaciig` → `isac-ii`), in the NetBox UI.
- **Files:** `netbox_naming/forms.py`, `netbox_naming/tables.py`, `netbox_naming/views.py`, `netbox_naming/urls.py`, `netbox_naming/navigation.py`, `netbox_naming/search.py`, `netbox_naming/templates/netbox_naming/namereplacement.html` (new), `netbox_naming/tests/test_views.py`, `docs/plan/name-replacements/rules-ui/plan.md`.
- **Docs:** docs/plan/name-replacements/rules-ui/plan.md#u2-management-ui
- **Acceptance:** view tests from plan.md pass; the browser check passes; full suite green; plan.md Status reads Implemented.
- **Out of scope:** showing which rules fired (deferred in plan.md § Decision); the model and engine (`rules-engine`).
- **Plan:** full.
- **Route:** routine
