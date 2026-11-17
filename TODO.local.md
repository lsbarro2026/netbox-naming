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
