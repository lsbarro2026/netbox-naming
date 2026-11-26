import json

from dcim.models import Site
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from extras.models import Tag
from users.models import Owner
from utilities.testing import TestCase

from netbox_naming.backup import RestoreError, export, restore
from netbox_naming.choices import CounterScopeChoices, TargetFieldChoices
from netbox_naming.engine import _scope_key
from netbox_naming.models import NameReplacement, NamingConvention, NamingCounter
from netbox_naming.tests.test_engine import EngineTestBase

NAME = TargetFieldChoices.NAME
SITE = CounterScopeChoices.SITE
LOCATION = CounterScopeChoices.LOCATION
GLOBAL = CounterScopeChoices.GLOBAL
HASHED = "sha256:" + "0" * 64


def _round_trip(data):
    """What a file holds: the export as JSON text, read back."""
    return json.loads(json.dumps(data))


def _wipe():
    NamingConvention.objects.all().delete()
    NameReplacement.objects.all().delete()
    NamingCounter.objects.all().delete()


def _replacement(replacement, *sources):
    row = NameReplacement(replacement=replacement, sources=list(sources))
    row.full_clean()
    row.save()
    return row


class BackupTestBase(EngineTestBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.admin = get_user_model().objects.create_user("admin", is_superuser=True)
        cls.tag = Tag.objects.create(name="Core", slug="core")
        cls.owner = Owner.objects.create(name="Network team")

    def populate(self):
        ap = self.convention(
            "ap##", name="ap", owner=self.owner, description="APs", counter_scope=SITE
        )
        ap.tags.add(self.tag)
        self.convention("sw##", name="sw", role=self.other_role)
        _replacement("AP", "access point").tags.add(self.tag)
        _replacement("AP", "wap")  # the replacement value isn't unique
        _replacement("SW", "switch")
        for key, value in (
            (_scope_key(NAME, GLOBAL, None, "sw", 2, ""), 3),
            (_scope_key(NAME, SITE, self.site.pk, "ap", 2, ""), 7),
            (_scope_key(NAME, LOCATION, self.room.pk, "lon|ap", 2, "-x"), 4),
            (HASHED, 9),
        ):
            NamingCounter.objects.create(scope_key=key, last_value=value)

    def export(self):
        return _round_trip(export(self.admin))

    def restore(self, data):
        return restore(data, self.admin)


class BackupRestoreTest(BackupTestBase):
    def test_export_wipe_restore_reproduces_everything(self):
        self.populate()
        data = self.export()
        self.assertEqual(len(data["conventions"]), 2)
        self.assertEqual(len(data["replacements"]), 3)
        self.assertEqual(len(data["counters"]), 4)
        location = next(c for c in data["counters"] if c.get("counter_scope") == LOCATION)
        self.assertEqual(
            (location["site"], location["location"], location["prefix"]), ("lon", "r101", "lon|ap")
        )

        _wipe()
        result = self.restore(data)

        self.assertEqual(self.export(), data)
        self.assertEqual(result.counts["conventions"]["created"], 2)
        self.assertEqual(result.counts["replacements"]["created"], 3)
        self.assertEqual(result.counts["counters"]["created"], 4)
        self.assertEqual(NamingConvention.objects.get(name="ap").owner, self.owner)
        self.assertEqual(list(NamingConvention.objects.get(name="ap").tags.all()), [self.tag])

    def test_restoring_the_same_file_again_changes_nothing(self):
        self.populate()
        data = self.export()
        result = self.restore(data)
        for section, total in (("conventions", 2), ("replacements", 3), ("counters", 4)):
            self.assertEqual(result.counts[section]["unchanged"], total, section)
            self.assertEqual(
                result.counts[section]["created"] + result.counts[section]["updated"], 0
            )
        self.assertEqual(self.export(), data)

    def test_updates_by_name_and_keeps_rows_not_in_the_file(self):
        self.populate()
        data = self.export()
        data["conventions"] = [c for c in data["conventions"] if c["name"] == "ap"]
        data["conventions"][0]["description"] = "Access points"
        pk = NamingConvention.objects.get(name="ap").pk

        result = self.restore(data)

        self.assertEqual(result.counts["conventions"]["updated"], 1)
        self.assertEqual(NamingConvention.objects.get(pk=pk).description, "Access points")
        self.assertTrue(NamingConvention.objects.filter(name="sw").exists())

    def test_a_counter_is_raised_but_never_lowered(self):
        self.populate()
        data = self.export()
        site_key = _scope_key(NAME, SITE, self.site.pk, "ap", 2, "")
        global_key = _scope_key(NAME, GLOBAL, None, "sw", 2, "")
        NamingCounter.objects.filter(scope_key=site_key).update(last_value=50)
        NamingCounter.objects.filter(scope_key=global_key).update(last_value=1)

        self.restore(data)

        self.assertEqual(NamingCounter.objects.get(scope_key=site_key).last_value, 50)
        self.assertEqual(NamingCounter.objects.get(scope_key=global_key).last_value, 3)

    def test_a_site_counter_follows_the_slug_to_a_new_pk(self):
        madrid = Site.objects.create(name="Madrid", slug="mad")
        NamingCounter.objects.create(
            scope_key=_scope_key(NAME, SITE, madrid.pk, "ap", 2, ""), last_value=5
        )
        data = self.export()
        NamingCounter.objects.all().delete()
        madrid.delete()
        new = Site.objects.create(name="Madrid", slug="mad")

        self.restore(data)

        key = _scope_key(NAME, SITE, new.pk, "ap", 2, "")
        self.assertEqual(NamingCounter.objects.get(scope_key=key).last_value, 5)

    def test_a_counter_for_a_missing_site_is_skipped_with_a_warning(self):
        madrid = Site.objects.create(name="Madrid", slug="mad")
        NamingCounter.objects.create(
            scope_key=_scope_key(NAME, SITE, madrid.pk, "ap", 2, ""), last_value=5
        )
        data = self.export()
        NamingCounter.objects.all().delete()
        madrid.delete()

        result = self.restore(data)

        self.assertFalse(NamingCounter.objects.exists())
        self.assertEqual(len(result.warnings), 1)
        self.assertIn("'mad'", result.warnings[0])

    def test_one_invalid_record_rolls_back_the_whole_restore(self):
        self.populate()
        data = self.export()
        _wipe()
        ap, sw = data["conventions"]
        sw["tags"] = ["missing-tag"]
        bad_template = {**ap, "name": "bad", "template": "ap{", "role": "switch", "tags": []}
        bad_cf = {
            **ap,
            "name": "bad-cf",
            "role": None,
            "device_type": "sw-1",
            "custom_field_data": {"nope": 1},
        }
        data["conventions"] = [ap, sw, bad_template, bad_cf]

        with self.assertRaises(RestoreError) as caught:
            self.restore(data)

        errors = "\n".join(caught.exception.errors)
        self.assertIn("'sw'", errors)
        self.assertIn("'bad'", errors)
        self.assertIn("nope", errors)
        self.assertFalse(NamingConvention.objects.exists())
        self.assertFalse(NameReplacement.objects.exists())
        self.assertFalse(NamingCounter.objects.exists())

    def test_sources_can_swap_between_replacements(self):
        _replacement("A", "x")
        _replacement("B", "y")
        data = self.export()
        for record in data["replacements"]:
            record["sources"] = ["y"] if record["replacement"] == "A" else ["x"]

        self.restore(data)

        self.assertEqual(NameReplacement.objects.get(replacement="A").sources, ["y"])
        self.assertEqual(NameReplacement.objects.get(replacement="B").sources, ["x"])

    def test_refuses_a_newer_format(self):
        with self.assertRaises(RestoreError):
            self.restore({"format_version": 2})


@override_settings(EXEMPT_VIEW_PERMISSIONS=[])
class BackupViewTest(TestCase):
    VIEW = ("netbox_naming.view_namingconvention", "netbox_naming.view_namereplacement")
    RESTORE = (
        "netbox_naming.add_namingconvention",
        "netbox_naming.change_namingconvention",
        "netbox_naming.add_namereplacement",
        "netbox_naming.change_namereplacement",
    )

    def setUp(self):
        super().setUp()
        self.url = reverse("plugins:netbox_naming:backup")

    def upload(self, content):
        return self.client.post(self.url, {"file": SimpleUploadedFile("backup.json", content)})

    def test_page_needs_view_permissions(self):
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.add_permissions(*self.VIEW)
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_export_downloads_json(self):
        _replacement("AP", "wap")
        self.add_permissions(*self.VIEW)
        response = self.client.get(reverse("plugins:netbox_naming:backup_export"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertEqual(json.loads(response.content)["replacements"][0]["replacement"], "AP")

    def test_restore_needs_add_and_change_permissions(self):
        self.add_permissions(*self.VIEW)
        response = self.upload(
            b'{"format_version": 1, "replacements": [{"replacement": "AP", "sources": ["wap"]}]}'
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(NameReplacement.objects.exists())

    def test_restore_creates_and_redirects(self):
        self.add_permissions(*self.VIEW, *self.RESTORE)
        response = self.upload(
            b'{"format_version": 1, "replacements": [{"replacement": "AP", "sources": ["wap"]}]}'
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(NameReplacement.objects.get().sources, ["wap"])

    def test_bad_files_are_form_errors_not_server_errors(self):
        self.add_permissions(*self.VIEW, *self.RESTORE)
        response = self.upload(b"\xff not json")
        self.assertEqual(response.status_code, 200)
        self.assertIn("file", response.context["form"].errors)

        response = self.upload(b'{"format_version": 2}')
        self.assertEqual(response.status_code, 200)
        self.assertIn("format_version 2", response.context["errors"][0])
