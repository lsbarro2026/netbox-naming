# rules-engine — research

FEAT-20, 2026-11-10. Segment `rules-engine` of [`name-replacements`](../overview.md). Read-only
research; the plan (FEAT-21) decides and writes `plan.md`. Findings are cited below as R1–R12.

## Question

How should static string replacements (`isacii` → `isac-ii`; many-to-one: `isaciil1`, `isaciig` →
`isac-ii`) be applied to generated names so that numbering, the inventory reverse-match, length
checks and uniqueness keep working? Token-level or whole-name, global or scoped, which matching
order, and what model holds the rules.

## Current implementation

- **R1 — one token resolver.** `resolve_token()` (`netbox_naming/templating.py:87`) maps a token
  name to `str | None` through `TOKENS` (`templating.py:60`) or a `cf_` lookup. It is pure: no DB
  access. Its result is consumed in exactly two render sites:
  - `engine._render()` (`netbox_naming/engine.py:142`, value at `:153`) builds `(prefix, width,
    suffix)`;
  - `preview._shape()` (`netbox_naming/preview.py:109`, value at `:120`) renders a partial template
    when a token is missing.
  `_nested()` (`engine.py:131`) calls it only for truthiness of `name` / `asset_tag`.
- **R2 — nested values are not re-resolved.** In `_render`, a nested field's text comes from
  `nested.get(part.name)` (`engine.py:153`): the already-final `Proposal.value` of the other
  convention. A token-level rule applied inside `_render` therefore runs once per value, never
  twice across nesting.
- **R3 — the counter keys and scans on the rendered prefix/suffix.** `_numbered()`
  (`engine.py:214`) keys sequences by `(prefix, width, suffix)`; `_scope_key()` (`engine.py:255`)
  embeds the prefix and suffix verbatim; `_taken_numbers()` (`engine.py:262`) scans existing
  devices with `^{re.escape(prefix)}([0-9]{w}){re.escape(suffix)}$`, `iregex` for `name`.
- **R4 — length and uniqueness see the final value.** `_check_length()` (`engine.py:168`) and the
  `_domain()` lookups (`engine.py:174`, used by `_fixed` and `_Sequence`) operate on the fully
  rendered string.
- **R5 — the inventory regex is per-token `(.+?)`.** `series_pattern()` (`netbox_naming/generator.py:83`)
  escapes literals exactly, uses `([0-9]{w})` for the run and `(.+?)` for every token (tail:
  `[A-Za-z0-9._-]+`), case-insensitive for `name`. `inventory()` (`generator.py:114`) groups matches
  by the folded token captures (`_captures`, `generator.py:157`); `_next_free()` (`generator.py:200`)
  re-previews a representative and returns `None` when the proposal's captures differ from the
  series key (`generator.py:216`).
- **R6 — model.** `NamingConvention(PrimaryModel)` (`netbox_naming/models.py:21`); validation in
  `clean()`. No rule table exists. `NamingCounter` is a plain `models.Model` (`models.py:166`).

## Findings (cited)

All external sources accessed 2026-11-10.

- **R7 — NetBox base classes for plugins.** The plugin docs list `NetBoxModel` (feature mixins:
  change logging, custom fields, tags, event rules, …) and, "added to the plugins API in NetBox
  v4.5", `PrimaryModel` ("extends NetBoxModel with `description` and `comments` fields" plus an
  optional `owner`), `OrganizationalModel` (required unique `name` and `slug`) and
  `NestedGroupModel`. `ChangeLoggingMixin` "Provides change logging support for a model. Adds the
  `created` and `last_updated` fields." Sources:
  <https://netboxlabs.com/docs/netbox/en/stable/plugins/development/models/>,
  <https://netboxlabs.com/docs/netbox/v4.5/plugins/development/models> (2026-11-10). This plugin
  supports 4.6–4.7 (`COMPATIBILITY.md`), so all are available. `OrganizationalModel`'s required
  `slug` fits a rule table poorly; `PrimaryModel` matches `NamingConvention`.
- **R8 — ArrayField on a PrimaryModel is a NetBox idiom.** `ServiceBase.port_mappings =
  ArrayField(base_field=models.CharField(max_length=63), …)`, shared by `ServiceTemplate(…,
  PrimaryModel)` and `Service(…, PrimaryModel)`. Source:
  <https://raw.githubusercontent.com/netbox-community/netbox/main/netbox/ipam/models/services.py>
  (`main` branch, 2026-11-10; not checked against the 4.6/4.7 tags).
- **R9 — the REST API runs model validation.** `ValidatedModelSerializer` "Extends the built-in
  ModelSerializer to enforce calling full_clean() on a copy of the associated instance", via
  `instance.full_clean(validate_unique=False)`. So cross-row checks in `clean()` cover the API as
  well as forms; field-level `unique=True` is not re-checked there (the DB still enforces it).
  Source: <https://raw.githubusercontent.com/netbox-community/netbox/main/netbox/netbox/api/serializers/base.py>
  (`main` branch, 2026-11-10).
- **R10 — regex alternation is first-match, not longest-match.** "REs separated by `'|'` are tried
  from left to right. When one pattern completely matches, that branch is accepted … the `'|'`
  operator is never greedy." `re.sub` replaces "the leftmost non-overlapping occurrences". So a
  single pattern of sources sorted longest-first gives leftmost-longest matching in one pass, and
  replacement text is never re-scanned. Source: <https://docs.python.org/3/library/re.html>
  (2026-11-10).
- **R11 — comparable tool: python-slugify `replacements`.** Takes an ordered iterable of pairs,
  e.g. `replacements=[['|', 'or'], ['%', 'percent']]`, applied sequentially. Its default applies
  them in two passes (before and after cleanup), so non-idempotent rules chain (`a`→`aa` yields
  `aaaa`); later versions added `replacement_stage` (`pre` / `post` / `both`) to control it.
  Sources: <https://pypi.org/project/python-slugify/>, <https://libraries.io/pypi/python-slugify>
  (2026-11-10; the release that added `replacement_stage` was not verified). Lesson: sequential
  pair lists make order and chaining user-visible; a single-pass, longest-first match avoids both.
- **R12 — whole-name rewrite against the counter.** From R3: the scan pattern is built from the
  *unreplaced* prefix, so names produced by rewriting the final value are never found by the scan
  or the uniqueness `taken` set → numbers restart or collide. A source that spans the
  prefix/number boundary (e.g. one ending in a digit) would rewrite the number's digits. A rule
  hitting a template literal makes `series_pattern()`'s exact-literal match (R5) miss every new
  name.

## Options

### Where replacements apply

- **(a) Token-level — replace inside each resolved token value before rendering.** The prefix and
  suffix already contain replaced text, so the counter key, the scan (R3), length and uniqueness
  (R4) are unchanged in code and correct in effect. `series_pattern()` (R5) matches old and new
  names alike because tokens are `(.+?)`; old (`isacii-sw03`) and new (`isac-ii-sw01`) names fall
  into separate series, and the old series gets `next=None` through the existing capture check in
  `_next_free` — the same path as "the device has moved". Literals the user typed are never
  rewritten. Changes: `_render` and `_shape` (R1), plus loading the rules.
- **(b) Whole-name — rewrite the rendered value.** Breaks the counter scan and uniqueness (R12),
  can corrupt the number, rewrites literals and breaks `series_pattern`. Making it work means
  rewriting prefix and suffix separately and forbidding sources that touch literals — which is (a)
  with extra failure modes.

### Which tokens

Every resolved token except `{tail}` (typed by the user, validated by `_TAIL_RE`, `engine.py:33`)
and `{name}` / `{asset_tag}` (already-produced values, whether from the context or nested — R2).
Includes slugs, names, `serial` and `cf_*`; restricting to slug tokens is narrower than the
request ("whenever 'isacii' was used in a name").

### Scope

- **Global table** — matches the request; one lookup per call.
- **Per-convention or per-token scoping** (FK to `NamingConvention`, or a token-name field) — not
  asked for; adds resolution order between scopes. Defer.

### Matching

- **Substring, case-insensitive**, matching `series_pattern()` and `_fixed()`'s folding for names;
  the replacement is inserted verbatim.
- **One pass, longest source first** (R10): compile `(?i)(src1|src2|…)` with sources sorted by
  length descending (ties by text), substitute through a dict keyed by folded source. `isaciil1`
  beats `isacii` at the same position; output is never re-scanned, so no chaining (cf. R11).
- Rejected: sequential pair list (order-dependent, chains), whole-value-only match (misses
  `isacii-l1`-style slugs the request describes).

### Model shape

- **One row per replacement, `sources = ArrayField(CharField)`** — mirrors the request's "two-to-one"
  and the overview's "many sources → one replacement" form; NetBox precedent (R8). Cross-row,
  case-insensitive source uniqueness lives in `clean()`, which covers the API (R9); the engine
  breaks a residual race deterministically (lowest pk wins).
- **One row per source (`source`, `replacement`)** with a `UniqueConstraint(Lower("source"))` —
  DB-enforced uniqueness and the simplest table/filterset; many-to-one is several rows, so the UI
  needs a multi-create form or bulk import.
- Base class: `PrimaryModel` either way (R7), as `NamingConvention` uses.

### Existing names

Rules apply to newly produced values only; no device is renamed (assumed by the item, consistent
with the engine never saving a Device, `engine.py:3`).

## Verdict: Extend

Token-level replacement (a) fits the existing structure without a refactor:

- every token value flows through one pure resolver into two render sites (R1), so the change is a
  pure `apply_replacements(text, compiled)` helper beside `resolve_token` (keeping `templating.py`
  DB-free), called from `_render` and `_shape`, with the rules loaded once per `preview` /
  `allocate` call;
- nesting cannot double-apply (R2);
- the counter, scan, length and uniqueness checks work on rendered text and need no change (R3, R4);
- the inventory regex already tolerates changed token values and degrades old series through an
  existing path (R5);
- the alternative (b) breaks the counter and inventory outright (R12).

No re-segmentation is needed: the overview's contract already leaves the model's fields to
`plan.md`, and nothing here moves work between `rules-engine` and `rules-ui`.

## Risks

- **Substring false hits** — a short source can match inside an unrelated longer value; mitigated
  by longest-first, and documented for users.
- **A rule change starts a new counter series** — the replaced prefix gets a new scope key and scan,
  so numbering restarts (e.g. at 01) beside the old devices, which keep their names. Expected, but
  worth a line in the docs.
- **Length** — a longer replacement can push a value past `max_length`; already raised as
  `TooLong` (R4), now for a reason the user may not expect.
- **Overlap with FEAT-19** (numbering controls) in `engine.py`; token-level replacement touches
  `_render` only, not `_Sequence`/`_numbered`, so the conflict surface is small.
- **One extra query per call** (plus nesting) to load the rules; negligible next to the scans.
- **Uniqueness race** under the ArrayField shape (two concurrent edits claiming one source) —
  harmless given the deterministic tie-break.

## Open questions for the plan

1. Model shape — `sources` ArrayField per replacement vs one row per source. This is the contract
   `rules-ui` (FEAT-22) builds against. Recommendation: ArrayField.
2. Do rules apply to `asset_tag` conventions as well as `name`? Recommendation: both (one global
   table; the request is about slugs flowing into produced values).
3. Allow an empty replacement (deleting a substring)? Recommendation: no — it can empty a token and
   raise `MissingToken`.
4. Source validation: non-empty, no duplicate (case-insensitive) within or across rows; is any
   character set restriction needed? Recommendation: none beyond non-empty, since rules apply after
   parsing.
5. Should the convention detail page or the generator show which rules fired? Probably a
   `rules-ui` concern; not needed for correctness.
