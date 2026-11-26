# TODO

## Admin

## Open
### BUG-3 — NetBox 4.6 reports unmigrated model changes: make migration state match on 4.6 and 4.7
- **What:** On NetBox 4.6.x, `manage.py migrate` warns "Your models in app(s): 'netbox_naming' have changes that are not yet reflected in a migration". No model field changed since `0003_namereplacement` (the only later change to `netbox_naming/models.py` is the `sources_display` `@property` on `NameReplacement`, which Django ignores). The cause is the drift already documented in `dev/README.md` ("Other NetBox versions"): NetBox 4.7 added `related_name="+"` to the `owner` FK that the plugin's `PrimaryModel` subclasses (`NamingConvention`, `NameReplacement` in `netbox_naming/models.py`) inherit, and the migrations were generated on 4.7. `0001_initial.py` and `0003_namereplacement.py` both record `owner` with `related_name="+"`, so on 4.6 the model state differs and Django proposes an `AlterField`. Make the plugin's migration state identical on 4.6.0 and 4.7.x, so `makemigrations --check` is clean on both. Then add a test that keeps it clean.
- **Why:** every 4.6 operator sees the warning on every upgrade. It looks like a broken release, and a 4.6 user who obeys it and runs `makemigrations` creates a stray migration in site-packages.
- **Request:** "Should we implement something to make this a proper professional netbox plugin, considering this message? … Your models in app(s): 'netbox_naming' have changes that are not yet reflected in a migration … ((venv) ) [root@netbox-dev netbox]#". The user confirmed the host runs NetBox 4.6.x.
- **Files:** `netbox_naming/models.py`, `netbox_naming/tests/test_plugin.py` (or a new `netbox_naming/tests/test_migrations.py` (new)), `dev/README.md`.
- **Docs:** `dev/README.md#Other NetBox versions` (its "Don't commit that migration" note becomes wrong once the drift is gone: replace it with the new invariant).
- **Approach (hypothesis):** declare `owner` explicitly on each `PrimaryModel` subclass, overriding the inherited field (Django allows overriding a field inherited from an abstract base). Use the 4.7 definition: `ForeignKey(to="users.Owner", on_delete=PROTECT, related_name="+", blank=True, null=True)`. Copy the exact kwargs from the 4.7 `OwnerMixin` (assumed to live in NetBox's `netbox/models/mixins.py`, so check it there). If the override is clean on both versions, no new migration should be needed. If it isn't viable (for example, the 4.6 `OwnerMixin` relies on the reverse accessor somewhere), pick another route and record why in the commit message.
- **Invariants:** no schema change and no new migration file unless one is truly unavoidable. Any new migration's `dependencies` may name only NetBox migrations that exist in 4.6.0 (see the comment in `0003_namereplacement.py`). Existing 4.6 and 4.7 databases must migrate with no operations.
- **Acceptance:** on both dev stacks (`dev/README.md` gives the commands for the default 4.7.3 stack and for `NETBOX_VERSION=v4.6.0 … -p netbox-naming-dev-v46`):
  - `manage.py makemigrations netbox_naming --check --dry-run` exits 0 and prints "No changes detected".
  - `manage.py test netbox_naming --keepdb` passes, including a new test that calls `call_command("makemigrations", "netbox_naming", "--check", "--dry-run")` and fails on drift. NetBox's `makemigrations` requires `DEVELOPER=true`, which the dev stack sets; if the test can't run without it, skip with a clear reason (assumed).
- **Gotchas:** NamingCounter is a plain `models.Model` with no `owner`, so leave it alone. Check that the override doesn't change the field's form or filterset behaviour (`netbox_naming/forms.py`, `netbox_naming/filtersets.py` use the inherited owner support, assumed).
- **Out of scope:** CI workflows (the repo has no `.github/`); adding support for NetBox 4.8; anything beyond the `owner` drift. If `--check` on 4.6 shows a *second*, different drift, file it separately instead of widening this item.
- **Open questions:** whether overriding `owner` works cleanly on 4.6.0 (assumed: yes; if not, see Approach).
- **Plan:** full.
- **Source:** user request, 2026-11-26.
- **Route:** judgment
