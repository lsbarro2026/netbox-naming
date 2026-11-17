# TODO

## Admin

## Open
### FEAT-23 — name-replacements: Acceptance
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

### BUG-2 — Plugin fails to import on NetBox 4.6.0: NameReplacementPanel uses attrs.ArrayAttr
- **What:** `NameReplacementPanel` in `netbox_naming/views.py` declares `sources = attrs.ArrayAttr("sources")`. On NetBox 4.6.0 `netbox.ui.attrs` has no `ArrayAttr`, so importing `netbox_naming.views` raises `AttributeError`, `netbox_naming.urls` (which imports `views`) fails, and every `manage.py` command dies with `ImportError: Module "netbox_naming.urls" does not define a "urlpatterns" attribute/class`. Replace it with something that exists in 4.6.0 and renders the same comma-separated list (likely a plain `attrs.TextAttr` over a small accessor on `NameReplacement` that returns `", ".join(self.sources)`, or a `TemplatedAttr` — pick whichever is the smaller diff; this is a hypothesis, not verified against 4.6.0 source).
- **Why:** the plugin declares `min_version = "4.6.0"` in `netbox_naming/__init__.py` (and `COMPATIBILITY.md` lists 4.6.0 – 4.7.x), but it does not load at all on 4.6.0, which takes the whole NetBox instance down, not just this page.
- **Request:** "python manage.py migrate … AttributeError: module 'netbox.ui.attrs' has no attribute 'ArrayAttr'" (traceback from a NetBox 4.6.0 install at `/opt/netbox-community/netbox-4.6.0`, plugin installed in its venv).
- **Repro:** install the plugin in NetBox 4.6.0, run `python manage.py migrate` → the traceback above. Note: `ArrayAttr` is present in NetBox 4.6.4 (`/opt/netbox-4.6.4/netbox/netbox/ui/attrs.py`, `class ArrayAttr(TextAttr)`), so the default test run on 4.6.4/4.7.3 does not catch this.
- **Files:** `netbox_naming/views.py`, `netbox_naming/models.py` (only if an accessor is added), `netbox_naming/tests/test_views.py`.
- **Docs:** `dev/README.md#` (the NetBox 4.6.0 compose recipe, for the verification run only; no doc change expected).
- **Gotchas:** the other attrs used in `views.py` (`TextAttr`, `ChoiceAttr`, `RelatedObjectAttr`, `NumericAttr`) are not verified against 4.6.0 either — check every `attrs.*` name in `views.py` exists in 4.6.0, and any other `netbox.ui`/`extras.ui` import there. `ArrayAttr` renders null/empty arrays as the placeholder, so keep that behaviour (empty `sources` should show the placeholder, not an empty string). The 4.6.0 source is not on this machine; verify by running against the 4.6.0 image per `dev/README.md`.
- **Out of scope:** raising `min_version`, changing `COMPATIBILITY.md`, changing the list/table views or the model's `sources` field.
- **Acceptance:** with `NETBOX_VERSION=v4.6.0`, `docker compose -p netbox-naming-dev-v46 up --build` then `… exec netbox /opt/netbox/venv/bin/python /opt/netbox/netbox/manage.py test netbox_naming --keepdb` (commands in `dev/README.md`) → NetBox starts, the plugin imports, and the suite passes; a NameReplacement detail page shows its `sources` as a comma-separated list. The same suite still passes on the default `v4.7.3`.
- **Open questions:** none (supporting 4.6.0 is the existing declared contract).
- **Plan:** fast.
- **Source:** user request, 2026-11-17.
- **Route:** routine
