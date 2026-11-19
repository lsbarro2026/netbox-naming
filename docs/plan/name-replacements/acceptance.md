# Name replacements: acceptance

FEAT-23, 2026-11-19. Checks the [Request](overview.md#request) end to end now that every segment has
landed ([rules-engine](rules-engine/plan.md): FEAT-24, FEAT-25; [rules-ui](rules-ui/plan.md):
FEAT-26, FEAT-27; NetBox 4.6.0 import fix BUG-2).

**Result: pass.** Every check passed and no bugs were filed.

## Setup

- Dev stack (`dev/`, NetBox v4.7.3) running commit `25e590f`. NetBox 4.6.0 was not re-run here: BUG-2
  ran the suite on it the same week (315 tests).
- Fixtures, seeded in `nbshell` and removed afterwards:
  - Site `acc-site` with Locations whose slugs are `isacii-l1`, `isaciil1`, `isaciig` and `isacii`.
  - Role `acc-switch`.
  - Conventions `{location_slug}-sw##` (name) and `{location_slug}-at##` (asset tag), both numbered,
    global counter, scoped to that role.
  - One device `isacii-sw03` in Location `isacii`, created before any rule existed.
- Rules: `isaciil1, isaciig → isac-ii` (created in the UI, C4) and `isacii → isac-ii` (created over
  the API, C5).

## Checks

Checks C1–C5 and C7 test the request as written. C2, C3a and C6 test what the request implies, as
settled in the rules-engine plan's Decision section.

| # | Clause | Check | Result |
|---|---|---|---|
| C1a | slug `isacii-…` → `isac-ii-…` in **preview** | `engine.preview`, and the convention editor's live preview (`TemplatePreviewView`) | PASS |
| C1b | … in **allocate** | `engine.allocate` (Python API only; no UI or API caller exists), in a rolled-back transaction | PASS |
| C1c | … in the **generator** | Generate names page | PASS |
| C2 | "whenever 'isacii' was used" | substring inside a longer token value; applies to asset tags too | PASS |
| C3 | two-to-one: `isaciil1`, `isaciig` → `isac-ii` | one rule with two sources; both Locations render `isac-ii-sw01` | PASS |
| C3a | longest source wins | `isaciil1` matches the `isaciil1` rule, not `isacii` + `l1` | PASS |
| C4 | create and edit a rule in the **UI** | add, edit, detail, list and delete pages; Naming menu entry | PASS |
| C5 | create and edit a rule over the **REST API** | POST, PATCH, GET, filter, clash and DELETE on `/api/plugins/naming/namereplacements/` | PASS |
| C6 | existing names untouched | the old device keeps its name; Inventory keeps the old series apart | PASS |
| C7 | suite green | `manage.py test netbox_naming --keepdb` | PASS |

## Evidence

**C1a, C1b, C2, C3, C3a: engine (`nbshell`).** Both rules were present:

```
PREVIEW isacii-l1: names=['isac-ii-l1-sw01', 'isac-ii-l1-sw02'] asset_tags=['isac-ii-l1-at01']
PREVIEW isaciil1: names=['isac-ii-sw01', 'isac-ii-sw02'] asset_tags=['isac-ii-at01']
PREVIEW isaciig: names=['isac-ii-sw01', 'isac-ii-sw02'] asset_tags=['isac-ii-at01']
PREVIEW isacii: names=['isac-ii-sw01', 'isac-ii-sw02'] asset_tags=['isac-ii-at01']
ALLOCATE isacii-l1: ['isac-ii-l1-sw01'] then ['isac-ii-l1-sw02']; asset_tag isaciig: ['isac-ii-at01']
AFTER ROLLBACK preview isacii-l1: ['isac-ii-l1-sw01']
```

- `isacii-l1` → `isac-ii-l1`: the replacement is a substring inside a longer value (C2).
- `isaciil1` → `isac-ii`, not `isac-iil1`: the longest source wins (C3a).

**C1a: editor live preview.** POST to `/plugins/naming/preview/` as admin through Django's test client:

```
location isaciil1:  isac-ii-sw01 isac-ii-sw02 isac-ii-sw03 isac-ii-sw04 isac-ii-sw05
location isacii-l1: isac-ii-l1-sw01 … isac-ii-l1-sw05
template {location_slug}-{rack}-sw##, location isaciig:
  {rack}: filled in from the device being named. Shape: isac-ii-‹rack›-sw##
```

The convention detail page's Sample values panel shows only the shape (`‹location_slug›-sw##`, "Needs
a Location to show real numbers."). It has no Location to resolve, so there is nothing to replace;
this is expected, not a gap.

**C1c, C3: Generate names page** (`/plugins/naming/generate/?role=…&location=…&count=3`):

| Location | Names | Asset tags |
|---|---|---|
| `isacii-l1` | `isac-ii-l1-sw01`, `…sw02`, `…sw03` | `isac-ii-l1-at01`, `…at02`, `…at03` |
| `isaciil1` | `isac-ii-sw01`, `…sw02`, `…sw03` | `isac-ii-at01`, `…at02`, `…at03` |
| `isaciig` | `isac-ii-sw01`, `…sw02`, `…sw03` | `isac-ii-at01`, `…at02`, `…at03` |
| `isacii` | `isac-ii-sw01`, `…sw02`, `…sw03` | `isac-ii-at01`, `…at02`, `…at03` |

**C4: UI.**

- **Add:** on Naming → Name Replacements → Add, Sources was typed as `isaciil1⏎isaciig⏎` with a
  trailing blank line, and Replacement as `isac-ii`. The detail page showed Sources
  `isaciil1, isaciig` and Replacement `isac-ii`, and the changelog recorded "Created name replacement
  isaciil1, isaciig → isac-ii". The trailing blank line was dropped.
- **Edit:** the Sources textarea showed `isaciil1` and `isaciig` one per line. A description was set
  and saved; the changelog recorded "Modified …".
- **List:** both rules were listed with Replacement, Sources and Description columns.
- **Delete:** deleting `isacii → isac-ii` showed "Deleted name replacement isacii → isac-ii", and
  the list dropped to one result.
- **Menu:** the Naming menu has a "Name Replacements" entry with an Add button.

**C5: REST API.** A v2 token was provisioned for admin and revoked afterwards:

```
POST  {"sources":["isacii"],"replacement":"isac-ii"}  → 201 display "isacii → isac-ii"
POST  {"sources":["tmpa","tmpb"],"replacement":"tmp"} → 201
PATCH sources [tmpa,tmpb,tmpc], description           → 200 sources ["tmpa","tmpb","tmpc"]
GET   detail                                          → 200, sources is a JSON list
POST  {"sources":["ISACIIG"],"replacement":"x"}       → 400 "'isaciig' is already a source of
                                                             replacement 'isaciil1, isaciig → isac-ii'."
GET   ?source=ISACIIL                                 → ['isaciil1, isaciig → isac-ii']
DELETE tmp                                            → 204
```

**C6: existing names.** The device `isacii-sw03` kept its name. The convention's Inventory tab lists
the series `isacii-sw##` with "Highest: isacii-sw03 · Next free: —". New names for Location `isacii`
start a separate series at `isac-ii-sw01` (see the Generate table).

**C7: test suite.** `Ran 339 tests in 16.810s — OK`.

## Gaps

None.
