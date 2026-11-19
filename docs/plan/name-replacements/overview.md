# Name replacements: plan overview

Filed by `/todo-expanded` on 2026-11-10. Each segment's research and plan live in
`docs/plan/name-replacements/<segment>/`. These docs stay after the work lands; they're never deleted.

## Request

Please add a new feature, name replacements:

This would be used in a situation where netbox has the slugs for a room, e.g. 'isacii-...' but the
user wanted the device names to be: 'isac-ii-...'. So, they could set a static replacement, such
that whenever 'isacii' was used in a name, it would be swapped with: 'isac-ii'. For this, please make
it so that you can have two-to-one swaps, e.g. 'isaciil1' and 'isaciig' go to 'isac-ii'.

## Segments

| Segment | Covers | Files | Chain | Research |
|---|---|---|---|---|
| `rules-engine` | `NameReplacement` model + migration; applying replacements wherever names are produced (allocate, preview, generator, inventory reverse-match) | `netbox_naming/models.py`, `netbox_naming/migrations/`, `netbox_naming/engine.py`, `netbox_naming/templating.py`, `netbox_naming/preview.py`, `netbox_naming/generator.py`, `netbox_naming/tests/` | FEAT-20 → FEAT-21 | yes: several viable approaches (token-level vs whole-name substitution, global vs per-convention, matching order), and doubt the counter scan / inventory regex carry a whole-name rewrite |
| `rules-ui` | Managing replacements: form (many sources → one replacement), table, views, URLs, navigation, REST API, filterset, search | `netbox_naming/forms.py`, `netbox_naming/tables.py`, `netbox_naming/views.py`, `netbox_naming/urls.py`, `netbox_naming/navigation.py`, `netbox_naming/api/`, `netbox_naming/filtersets.py`, `netbox_naming/search.py`, `netbox_naming/templates/netbox_naming/` | FEAT-22 | no: follows the `NamingConvention` CRUD/API pattern (`netbox_naming/views.py`, `netbox_naming/api/views.py`) |

Acceptance: FEAT-23, gated on every segment's Plan item, then on each segment's last
implementation item. Results: [`acceptance.md`](acceptance.md).

## Contracts

What the segments must agree on. A segment changes a contract only by stopping and raising it
(see below), never on its own.

- **`NameReplacement` model**: a `netbox.models` model in `netbox_naming/models.py`, migrated by
  `rules-engine`. Its fields (one row per source string vs one row with a list of sources; any
  per-convention or per-token scoping; case handling) are fixed in
  `docs/plan/name-replacements/rules-engine/plan.md` under Contracts, and that section is the
  contract `rules-ui` builds its form, table, serializer and filterset against. Requirement either
  way: several source strings can map to the same replacement (`isaciil1`, `isaciig` → `isac-ii`).
  Produced by `rules-engine`, consumed by `rules-ui`.

## Dependency order

`rules-ui`'s Plan (FEAT-22) waits on `rules-engine`'s Plan (FEAT-21): the model's shape decided
there changes how the form and serializer are built. Implementation items of `rules-ui` should be
gated on the `rules-engine` implementation item that adds the model and migration.

Note: FEAT-19 (numbering controls, in progress at filing) touches `models.py`, `migrations/`,
`engine.py`, `generator.py`, `forms.py`, `views.py` and `api/`; implementation items here will be
deferred against it by `next` until it lands.

## Re-segmentation

If research or planning shows this split is wrong (segments should merge or split, a new one is
needed, or a contract above must change), the item that finds it writes it up in its own doc and
stops for the user before filing anything. It does not re-cut other segments itself.
