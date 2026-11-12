# rules-engine — plan

FEAT-21, 2026-11-10. Segment `rules-engine` of [`name-replacements`](../overview.md). Builds on
[`research.md`](research.md) (findings cited as R1–R12).

## Status

Implemented (2026-11-12; R1 FEAT-24, R2 FEAT-25). Draft → Approved → Implemented.

## Decision

**Extend** — research's verdict is confirmed. Replacements apply to each resolved token value
before rendering, not to the finished name (R1–R5; a whole-name rewrite breaks the counter scan,
uniqueness and the inventory pattern, R12).

- **One global rule table**, applied to `name` and `asset_tag` conventions alike. Per-convention
  or per-token scoping is deferred: not asked for, and it adds an order between scopes.
- **Matching:** substring, case-insensitive; the replacement is inserted verbatim.
- **One pass, longest source first** (R10): at any position the longest matching source wins
  (`isaciil1` beats `isacii`), and replaced text is never re-scanned, so rules never chain (cf.
  R11).
- **Existing names are untouched.** Rules affect newly produced values only; nothing renames a
  device (the engine never saves one).

Research's open questions, settled: (1) `sources` is an ArrayField on one row per replacement;
(2) rules apply to both target fields; (3) an empty replacement is not allowed; (4) sources are
validated only for non-emptiness and case-insensitive uniqueness, no character-set limit; (5)
showing which rules fired is a `rules-ui` concern. No re-segmentation is needed.

## Design

### Pure helper (`netbox_naming/templating.py`)

`compile_replacements(pairs)` takes `(source, replacement)` pairs in priority order and returns a
`replace(text) -> str` function. `templating.py` stays DB-free.

- Sources are folded with `str.lower`; the first pair seen for a folded source wins (the loader
  orders by pk, so the lowest pk wins a cross-row duplicate that slipped past `clean()`).
- One regex `(?i)(s1|s2|…)` of `re.escape`d sources, sorted by length descending, then by text;
  `re.sub` with a callback that looks up the folded match.
- No pairs → identity function.

### Engine (`netbox_naming/engine.py`)

- `_load_replacements()`: one query, `NameReplacement.objects.order_by("pk")`, flattened to pairs,
  passed to `compile_replacements`.
- `preview` / `allocate` load once and pass the function through `_generate` → `_nested` (to the
  nested `_generate`) → `_render`. Nesting reuses the same load.
- `_render` applies it to every token value except `{tail}` (user-typed, validated by `_TAIL_RE`),
  `{name}` and `{asset_tag}` (already-produced values; a nested one was replaced at its own level,
  R2). Literals are never touched.
- `_nested`'s truthiness check is unchanged: a non-empty replacement cannot empty a token.
- Counter key, scan, length, uniqueness (`_numbered`, `_Sequence`, `_taken_numbers`, `_fixed`,
  `_check_length`) are unchanged: they operate on the already-replaced prefix/suffix (R3, R4).

### Preview (`netbox_naming/preview.py`)

`_shape` loads the rules (via the engine's loader) and applies them with the same exclusions, so
the partial shape shown on `MissingToken` matches what the engine would render.

### Generator (`netbox_naming/generator.py`)

No change. `series_pattern` matches tokens with `(.+?)`, so old (`isacii-sw03`) and new
(`isac-ii-sw01`) names fall into separate series; the old one gets `next=None` through
`_next_free`'s capture check (R5). Each `_next_free` call loads the rules once (one query per
series), accepted.

### User-visible consequences

- Changing a rule starts a new counter series for the affected prefix; numbering restarts beside
  the old devices, which keep their names.
- A short source can match inside an unrelated longer value; longest-first limits but does not
  prevent it.
- A longer replacement can push a value past the field's `max_length` → `TooLong`.

## Contracts

Consumes and does not change [overview.md § Contracts](../overview.md#contracts). This section
fixes the `NameReplacement` model that `rules-ui` (FEAT-22) builds its form, table, serializer and
filterset against:

- `NameReplacement(PrimaryModel)` in `netbox_naming/models.py` (inherits `description`,
  `comments`, `owner`, tags, custom fields, change logging — R7).
  - `replacement = models.CharField(max_length=100)` — required, non-empty.
  - `sources = ArrayField(base_field=models.CharField(max_length=100))` — required, at least one
    entry (R8).
  - `Meta.ordering = ("replacement", "pk")`.
  - `__str__`: `"isaciil1, isaciig → isac-ii"` (sources joined by `", "`, then `" → "`,
    then the replacement).
- Validation in `clean()` (runs for forms and the REST API, R9):
  - every source non-empty after `strip()`; the replacement non-empty;
  - no case-insensitive duplicate within the row's sources;
  - no case-insensitive clash with another row's sources (excluding `self.pk`), the error naming
    that row and source.
  - No DB constraint on source uniqueness; the engine's lowest-pk tie-break covers a race.
- Migration `0003_namereplacement`, depending on `0002_numbering_start_step` (latest at planning;
  re-check `netbox_naming/migrations/` when implementing).
- Engine API (`preview`, `allocate`, `find_convention`) signatures are unchanged.

## Test strategy

All tests run in the `dev/` container (`manage.py test netbox_naming --keepdb`).

- **`tests/test_templating.py`** (pure): longest-first (`isaciil1` vs `isacii`); two sources → one
  replacement; case-insensitive match, verbatim replacement; no chaining (`a→aa` yields `aa`);
  regex metacharacters in a source are escaped; no pairs → unchanged; duplicate folded source →
  first pair wins.
- **`tests/test_models.py`:** empty source, blank-only source, empty replacement, duplicate within a
  row, clash across rows (case-insensitive) are rejected; re-saving an existing row doesn't clash
  with itself; `__str__`.
- **`tests/test_engine.py`:** `{location_slug}-sw##` with slug `isaciil1` gives `isac-ii-sw01`;
  with an existing `isacii-sw03` device the new series starts at 01; literals and `{tail}` are not
  replaced; an asset_tag convention is replaced; a nested `{asset_tag}` is replaced once, not
  twice; `allocate` matches `preview`; a long replacement raises `TooLong`.
- **`tests/test_preview.py`:** `_shape` shows the replaced value when another token is missing.
- **`tests/test_generator.py`:** old and new names split into separate series; the old series has
  `next=None`, the new one the engine's next value.
- **Browser check** (dev NetBox): a Location with slug `isaciil1`, a `{location_slug}-sw##`
  convention, and a rule `isaciil1, isaciig → isac-ii` (created in the shell or admin until
  `rules-ui` lands); the Generate page shows `isac-ii-sw01`…

## Implementation breakdown

Filed as a chain R1 → R2. R1 waits on this Plan item. `rules-ui`'s implementation gates on R1.

### R1. NameReplacement model and migration

- **Scope:** `NameReplacement` in `netbox_naming/models.py` (fields, `Meta`, `__str__`, `clean()`
  exactly as in Contracts), `netbox_naming/migrations/0003_namereplacement.py`,
  `netbox_naming/tests/test_models.py`.
- **Route:** routine (every field and check is fixed by Contracts).
- **Acceptance:** model tests pass; `makemigrations --check` clean; full suite green.

### R2. Apply replacements when rendering

- **Scope:** `compile_replacements` in `netbox_naming/templating.py`; `_load_replacements` and the
  threading through `preview`/`allocate`/`_generate`/`_nested`/`_render` in
  `netbox_naming/engine.py`; `_shape` in `netbox_naming/preview.py`; tests in `test_templating.py`,
  `test_engine.py`, `test_preview.py`, `test_generator.py`. Sets this plan's Status to Implemented.
- **Route:** judgment (threading through nesting, token exclusions, matching semantics).
- **Acceptance:** the tests above pass; the browser check passes; full suite green; Status reads
  Implemented.

## Deviations

None yet.
