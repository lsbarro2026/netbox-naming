"""Export and restore all plugin data as one JSON document. Restore upserts and never deletes."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field

from dcim.models import Location, Site
from django.db import transaction
from extras.models import CustomField

from . import config
from .choices import CounterScopeChoices, TargetFieldChoices
from .engine import _KEY_SEP, _scope_key
from .forms import NameReplacementImportForm, NamingConventionImportForm
from .models import NameReplacement, NamingConvention, NamingCounter

__all__ = ("FORMAT_VERSION", "RestoreError", "RestoreResult", "export", "restore")

FORMAT_VERSION = 1
SECTIONS = ("conventions", "replacements", "counters")

_CONVENTION_FIELDS = (
    "name",
    "kind",
    "target_field",
    "template",
    "counter_scope",
    "number_start",
    "number_step",
    "tail_max_length",
    "description",
    "comments",
)
_REPLACEMENT_FIELDS = ("replacement", "sources", "description", "comments")
_KEY_MAX = NamingCounter._meta.get_field("scope_key").max_length


class RestoreError(Exception):
    def __init__(self, errors):
        super().__init__("; ".join(errors))
        self.errors = errors


@dataclass
class RestoreResult:
    counts: dict = field(default_factory=lambda: {s: Counter() for s in SECTIONS})
    warnings: list = field(default_factory=list)

    @property
    def summary(self):
        return "; ".join(
            f"{section}: {c['created']} created, {c['updated']} updated, {c['unchanged']} unchanged"
            for section, c in self.counts.items()
        )


def _common(obj):
    return {
        "owner": obj.owner.name if obj.owner_id else None,
        "tags": sorted(obj.tags.slugs()),
        "custom_field_data": obj.custom_field_data,
    }


def _convention(obj):
    return {
        **{f: getattr(obj, f) for f in _CONVENTION_FIELDS},
        "role": obj.role.slug if obj.role_id else None,
        "device_type": obj.device_type.slug if obj.device_type_id else None,
        **_common(obj),
    }


def _replacement(obj):
    return {**{f: getattr(obj, f) for f in _REPLACEMENT_FIELDS}, **_common(obj)}


def _counter(counter, sites, locations):
    """The counter with its scope pk as slugs; raw if the key can't be decoded; None if its scope is gone."""
    raw = {"scope_key": counter.scope_key, "last_value": counter.last_value}
    try:
        target, scope, pk, rest = counter.scope_key.split("|", 3)
        prefix, width, suffix = rest.split(_KEY_SEP)
        width = int(width)
        site = location = None
        if scope == CounterScopeChoices.SITE:
            site = sites.get(int(pk))
            if site is None:
                return None  # a deleted site's pk is never reused, so the counter is dead
        elif scope == CounterScopeChoices.LOCATION:
            location = locations.get(int(pk))
            if location is None:
                return None
            site = location.site
    except ValueError:
        return raw  # a sha256: key, or one this version doesn't know how to decode
    return {
        "target": target,
        "counter_scope": scope,
        "site": site.slug if site else None,
        "location": location.slug if location else None,
        "prefix": prefix,
        "width": width,
        "suffix": suffix,
        "last_value": counter.last_value,
    }


def export(user):
    """Every convention and replacement `user` may view, and every counter."""
    sites = Site.objects.in_bulk()
    locations = Location.objects.select_related("site").in_bulk()
    counters = (_counter(c, sites, locations) for c in NamingCounter.objects.order_by("scope_key"))
    return {
        "format_version": FORMAT_VERSION,
        "plugin_version": config.version,
        "conventions": [
            _convention(obj)
            for obj in NamingConvention.objects.restrict(user, "view")
            .select_related("role", "device_type", "owner")
            .prefetch_related("tags")
        ],
        "replacements": [
            _replacement(obj)
            for obj in NameReplacement.objects.restrict(user, "view")
            .select_related("owner")
            .prefetch_related("tags")
        ],
        "counters": [c for c in counters if c is not None],
    }


def restore(data, user):
    """Upsert `data` (the shape `export` returns) in one transaction; raise RestoreError on any bad record."""
    _check_shape(data)
    result, errors = RestoreResult(), []
    with transaction.atomic():
        conventions = NamingConvention.objects.in_bulk(field_name="name")
        pairs = [(r, conventions.get(_text(r, "name"))) for r in data.get("conventions", [])]
        _apply(
            pairs,
            NamingConventionImportForm,
            _convention,
            "name",
            user,
            result.counts["conventions"],
            errors,
        )
        _apply(
            _match_replacements(data.get("replacements", []), errors),
            NameReplacementImportForm,
            _replacement,
            "replacement",
            user,
            result.counts["replacements"],
            errors,
        )
        for record in data.get("counters", []):
            _restore_counter(record, result, errors)
        if errors:
            raise RestoreError(errors)
    return result


def _check_shape(data):
    if not isinstance(data, dict):
        raise RestoreError(["The file is not a backup: its top level is not an object."])
    version = data.get("format_version")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise RestoreError(["The file has no valid format_version."])
    if version > FORMAT_VERSION:
        raise RestoreError(
            [f"The file is format_version {version}; this plugin reads up to {FORMAT_VERSION}."]
        )
    for section in SECTIONS:
        records = data.get(section, [])
        if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
            raise RestoreError([f"'{section}' must be a list of objects."])


def _text(record, key):
    """record[key] if it is a string, else None (so a malformed value can't break a lookup)."""
    value = record.get(key)
    return value if isinstance(value, str) else None


def _match_replacements(records, errors):
    """(record, existing row or None) pairs. The replacement value isn't unique, so a shared source breaks ties."""
    by_value = defaultdict(list)
    for row in NameReplacement.objects.all():
        by_value[row.replacement].append(row)
    per_value = Counter(_text(r, "replacement") for r in records)
    claimed, pairs = set(), []
    for record in records:
        value = _text(record, "replacement")
        rows = by_value.get(value, [])
        candidates = [row for row in rows if row.pk not in claimed]
        sources = record.get("sources")
        folded = (
            {s.lower() for s in sources if isinstance(s, str)}
            if isinstance(sources, list)
            else set()
        )
        overlap = [row for row in candidates if folded & {s.lower() for s in row.sources}]
        if len(overlap) > 1:
            errors.append(
                f"Replacement '{value}': its sources match several existing replacements."
            )
            continue
        if overlap:
            match = overlap[0]
        elif len(rows) == len(candidates) == per_value[value] == 1:
            match = candidates[0]
        else:
            match = None
        if match is not None:
            claimed.add(match.pk)
        pairs.append((record, match))
    # Clear the sources the restore will rewrite, so moving one between rows can't trip clean() midway.
    changing = [obj.pk for record, obj in pairs if obj is not None and _replacement(obj) != record]
    NameReplacement.objects.filter(pk__in=changing).update(sources=[])
    return pairs


def _apply(pairs, form_class, serialize, key, user, counts, errors):
    """Create or update each record through the CSV import form, so validation matches CSV import."""
    model = form_class._meta.model
    label = model._meta.verbose_name.capitalize()
    changeable = set(model.objects.restrict(user, "change").values_list("pk", flat=True))
    custom_fields = {cf.name for cf in CustomField.objects.get_for_model(model)}
    created, updated = [], []
    for record, obj in pairs:
        name = f"{label} '{record.get(key)}'"
        if obj is not None and serialize(obj) == record:
            counts["unchanged"] += 1
            continue
        if obj is not None and obj.pk not in changeable:
            errors.append(f"{name}: you may not change it.")
            continue
        cf_data = record.get("custom_field_data") or {}
        if not isinstance(cf_data, dict):
            errors.append(f"{name}: custom_field_data must be an object.")
            continue
        if unknown := sorted(set(cf_data) - custom_fields):
            errors.append(f"{name}: no custom field named: {', '.join(unknown)}.")
            continue
        if obj is None:
            obj = model()
        else:
            obj.snapshot()
        obj.custom_field_data = dict(cf_data)
        form = form_class(data=record, instance=obj)
        for cf_name in form.custom_fields:
            del form.fields[cf_name]  # custom_field_data is set above and validated by the model
        if not form.is_valid():
            for field_name, messages in form.errors.items():
                where = "" if field_name == "__all__" else f"{field_name}: "
                errors.extend(f"{name}: {where}{message}" for message in messages)
            continue
        (updated if obj.pk else created).append(form.save().pk)
    for action, pks in (("add", created), ("change", updated)):
        if model.objects.restrict(user, action).filter(pk__in=pks).count() != len(pks):
            errors.append(f"{label}: the restored values are outside what you may {action}.")
    counts["created"] += len(created)
    counts["updated"] += len(updated)


def _restore_counter(record, result, errors):
    last_value = record.get("last_value")
    if not isinstance(last_value, int) or isinstance(last_value, bool) or last_value < 0:
        errors.append(f"Counter {record}: last_value must be a non-negative integer.")
        return
    if "scope_key" in record:
        key = record["scope_key"]
        if not isinstance(key, str) or not key or len(key) > _KEY_MAX:
            errors.append(f"Counter {record}: scope_key is not a valid key.")
            return
    else:
        key = _counter_key(record, result, errors)
        if key is None:
            return
    counts = result.counts["counters"]
    counter, created = NamingCounter.objects.get_or_create(
        scope_key=key, defaults={"last_value": last_value}
    )
    if created:
        counts["created"] += 1
        return
    # The lock allocation takes (engine._Sequence), so a concurrent allocation can't lose an increment.
    counter = NamingCounter.objects.select_for_update().get(pk=counter.pk)
    if last_value > counter.last_value:  # never lower a high-water mark
        counter.last_value = last_value
        counter.save(update_fields=["last_value"])
        counts["updated"] += 1
    else:
        counts["unchanged"] += 1


def _counter_key(record, result, errors):
    """The scope key on this instance, or None (with an error or a warning) if there isn't one."""
    target, scope = record.get("target"), record.get("counter_scope")
    prefix, width, suffix = record.get("prefix"), record.get("width"), record.get("suffix")
    if (
        target not in TargetFieldChoices.values()
        or scope not in CounterScopeChoices.values()
        or not isinstance(prefix, str)
        or not isinstance(suffix, str)
        or not isinstance(width, int)
        or isinstance(width, bool)
        or width < 1
    ):
        errors.append(
            f"Counter {record}: target, counter_scope, prefix, width or suffix is invalid."
        )
        return None
    site_slug, location_slug = record.get("site"), record.get("location")
    scope_pk = None
    if scope == CounterScopeChoices.SITE:
        site = Site.objects.filter(slug=site_slug).first()
        if site is None:
            result.warnings.append(
                f"Skipped the counter for {prefix!r}: no site with slug {site_slug!r}."
            )
            return None
        scope_pk = site.pk
    elif scope == CounterScopeChoices.LOCATION:
        # Location slugs are unique only per (site, parent), so require exactly one match.
        matches = list(Location.objects.filter(site__slug=site_slug, slug=location_slug)[:2])
        if len(matches) != 1:
            result.warnings.append(
                f"Skipped the counter for {prefix!r}: no single location {location_slug!r} "
                f"in site {site_slug!r}."
            )
            return None
        scope_pk = matches[0].pk
    return _scope_key(target, scope, scope_pk, prefix, width, suffix)
