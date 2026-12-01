# TODO

## Admin

## Open

### TEST-1 — Verify plugin works on NetBox 4.6.5
- **What:** Run the plugin's own checks against a real NetBox `v4.6.5` stack and report whether anything fails. Use the existing dev stack in `dev/` with a separate compose project, exactly as `dev/README.md#Other NetBox versions` describes (commands from `dev/`):
  1. `NETBOX_VERSION=v4.6.5 docker compose -p netbox-naming-dev-v46 up --build` (own project = own DB volume; never reuse a DB that 4.7 has migrated; both stacks publish port 8000, so stop any other stack first).
  2. `NETBOX_VERSION=v4.6.5 docker compose -p netbox-naming-dev-v46 exec netbox /opt/netbox/venv/bin/python /opt/netbox/netbox/manage.py test netbox_naming --keepdb`
  3. `... manage.py check` and `... manage.py makemigrations netbox_naming --check` (must be clean; `netbox_naming/tests/test_migrations.py` enforces the latter).
  4. Smoke the UI at http://localhost:8000 (admin / admin): Admin → Plugins lists `netbox_naming`; the NamingConvention and NameReplacement list/detail/add/edit pages and the generator/preview views load without errors.
  Then write the result (pass, or each failure with its output) in your final reply.
- **Why:** The plugin declares `min_version = "4.6.0"` / `max_version = "4.7.99"` in `netbox_naming/__init__.py`, but the dev default is `v4.7.3` and the README only names `v4.6.0` as the 4.6 example; `v4.6.5` has not been checked.
- **Request:** "verify that this plugin has no problems in netbox version 4.6.5".
- **Files:** `dev/README.md`, `COMPATIBILITY.md`, `netbox_naming/tests/query_counts.json`.
- **Docs:** none.
- **Acceptance:** On the `v4.6.5` stack, `manage.py test netbox_naming --keepdb` passes, `manage.py check` and `makemigrations netbox_naming --check` are clean, and the UI smoke pages in step 4 load with no error → a reply stating all three results, or listing each failure.
- **Gotchas:** `netbox_naming/tests/query_counts.json` pins per-view query counts (e.g. `namingconvention:list_objects_with_permission: 17`); a mismatch there on 4.6.5 is a NetBox-version difference, so report it rather than silently editing the numbers. `COMPATIBILITY.md` is stale (it lists plugin `0.1.x`; `pyproject.toml` is at `0.4.1`); only update it if the run passes and you can state the verified range truthfully. Docker 29.5.3 is installed on this machine; whether the image tag `netboxcommunity/netbox:v4.6.5` exists was not checked (assumed it does).
- **Out of scope:** Fixing any failure beyond a one-line obvious fix; for anything larger, report it and stop (the user will file a BUG item). Do not change `min_version`/`max_version`, the dev default `v4.7.3`, or the Dockerfile.
- **Open questions:** none.
- **Plan:** fast.
- **Source:** user request, 2026-12-01.
- **Route:** routine
