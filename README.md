# netbox-naming

A NetBox plugin that generates and validates device names from naming conventions.

It adds a **Naming** menu with these pages:

- **Naming Conventions**: define name and asset tag templates, scoped by device role and type.
- **Name Replacements**: substitutions applied to token values, such as `access point` → `AP`.
- **Generate names**: preview the next names or asset tags a convention will produce.
- **Inventory**: list the values already in use for each convention.
- **Backup / restore**: export or import all plugin data as one JSON file.

## Backup and restore

**Naming → Backup / restore** exports every convention, every name replacement and the number
counters as one JSON file. Use it to back up the plugin's data, or to move it to another NetBox
instance or plugin version.

Restoring a file creates the records it holds and updates the ones that already exist. Conventions
match on name, and replacements on their replacement value. Restore never deletes anything, and it
never lowers a counter. Role, device type, tags and owner are written by slug or name, and a
site- or location-scoped counter follows its site's slug to the matching site on the target. If any
record is invalid, or refers to something missing on the target, nothing is restored and the page
lists the errors.

Export needs view permission on conventions and replacements. Restore needs add and change
permission on both.

## Install

Install into the NetBox virtual environment:

```sh
source /opt/netbox/venv/bin/activate
pip install git+ssh://git@gitlab.triumf.ca/ist/net/netbox-naming.git
```

Enable the plugin in `configuration.py`:

```python
PLUGINS = ["netbox_naming"]
```

Apply the database migrations and restart NetBox:

```sh
cd /opt/netbox/netbox
python manage.py migrate
```

## Compatibility

See [COMPATIBILITY.md](COMPATIBILITY.md) for supported NetBox versions.

## Development

See [dev/README.md](dev/README.md) for the local Docker environment and how to run the tests.
