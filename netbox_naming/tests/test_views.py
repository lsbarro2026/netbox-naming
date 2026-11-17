from dcim.models import DeviceRole, DeviceType, Manufacturer
from django.test import override_settings
from django.urls import reverse
from utilities.testing import ViewTestCases
from utilities.testing.views import ModelViewTestCase

from netbox_naming.choices import CounterScopeChoices, KindChoices, TargetFieldChoices
from netbox_naming.forms import NameReplacementForm, NamingConventionForm
from netbox_naming.models import NameReplacement, NamingConvention


class NamingConventionViewTestCase(
    ViewTestCases.GetObjectViewTestCase,
    ViewTestCases.GetObjectChangelogViewTestCase,
    ViewTestCases.CreateObjectViewTestCase,
    ViewTestCases.EditObjectViewTestCase,
    ViewTestCases.DeleteObjectViewTestCase,
    ViewTestCases.ListObjectsViewTestCase,
    ViewTestCases.BulkImportObjectsViewTestCase,
    ViewTestCases.BulkDeleteObjectsViewTestCase,
):
    model = NamingConvention

    def _get_base_url(self):
        return "plugins:netbox_naming:namingconvention_{}"

    @classmethod
    def setUpTestData(cls):
        manufacturer = Manufacturer.objects.create(name="Acme", slug="acme")
        other_manufacturer = Manufacturer.objects.create(name="Beta", slug="beta")
        device_type = DeviceType.objects.create(manufacturer=manufacturer, model="AP-1", slug="ap-1")
        DeviceType.objects.create(manufacturer=manufacturer, model="Dup", slug="dup")
        DeviceType.objects.create(manufacturer=other_manufacturer, model="Dup", slug="dup")
        role = DeviceRole.objects.create(name="Access Point", slug="access-point")
        DeviceRole.objects.create(name="Switch", slug="switch")
        cls.role = role
        cls.device_type = device_type

        switch = DeviceRole.objects.get(slug="switch")
        # One slot per (target_field, role, device_type), so each row takes a different one
        slots = (
            (TargetFieldChoices.NAME, role, device_type),
            (TargetFieldChoices.ASSET_TAG, role, None),
            (TargetFieldChoices.NAME, switch, None),
        )
        for i, (target_field, slot_role, slot_type) in enumerate(slots, start=1):
            NamingConvention.objects.create(
                name=f"Convention {i}",
                kind=KindChoices.NUMBERED,
                target_field=target_field,
                template=f"AP{i}-##",
                role=slot_role,
                device_type=slot_type,
            )

        cls.form_data = {
            "name": "New convention",
            "kind": KindChoices.NUMBERED,
            "target_field": TargetFieldChoices.NAME,
            "template": "SW-###",
            "role": switch.pk,
            "device_type": device_type.pk,
            "counter_scope": CounterScopeChoices.SITE,
            "description": "Switches",
            "tags": [],
        }
        cls.csv_data = (
            "name,kind,target_field,template,role,device_type,counter_scope",
            "Import 1,numbered,name,IMP1-##,access-point,,global",
            "Import 2,static,asset_tag,IMP2,,ap-1,",
            "Import 3,tail,name,X-{tail},switch,ap-1,global",
        )
        cls.csv_update_data = (
            "id,description",
            f"{NamingConvention.objects.get(name='Convention 1').pk},Updated 1",
            f"{NamingConvention.objects.get(name='Convention 2').pk},Updated 2",
            f"{NamingConvention.objects.get(name='Convention 3').pk},Updated 3",
        )

    @override_settings(EXEMPT_VIEW_PERMISSIONS=["*"], EXEMPT_EXCLUDE_MODELS=[])
    def _import_response(self, csv_rows):
        self.add_permissions("netbox_naming.add_namingconvention")
        return self.client.post(
            self._get_url("bulk_import"),
            {"data": "\n".join(csv_rows), "format": "csv", "csv_delimiter": ","},
        )

    def test_import_defaults_counter_scope(self):
        response = self._import_response(self.csv_data[:1] + ("Import 2,static,asset_tag,IMP2,,ap-1,",))
        errors = response.context["form"].errors if response.status_code == 200 else None
        self.assertEqual(response.status_code, 302, errors)
        self.assertEqual(
            NamingConvention.objects.get(name="Import 2").counter_scope, CounterScopeChoices.GLOBAL
        )

    def form(self, **data):
        fields = {
            "name": "Form convention",
            "kind": KindChoices.NUMBERED,
            "target_field": TargetFieldChoices.NAME,
            "template": "FC-###",
            "role": self.role.pk,
            "counter_scope": CounterScopeChoices.GLOBAL,
            "number_start": "1",
            "number_step": "1",
        }
        fields.update(data)
        return NamingConventionForm(data=fields)

    def test_form_drops_numbering_and_tail_values_hidden_for_the_kind(self):
        form = self.form(
            kind=KindChoices.STATIC, template="FIXED", number_start="5", tail_max_length="8"
        )
        self.assertTrue(form.is_valid(), form.errors)
        convention = form.save()
        self.assertEqual((convention.number_start, convention.tail_max_length), (1, None))

    def test_form_keeps_numbering_for_numbered(self):
        form = self.form(number_start="100", number_step="10")
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual((form.instance.number_start, form.instance.number_step), (100, 10))

    def test_form_padding_starts_at_the_run_width(self):
        convention = NamingConvention.objects.get(name="Convention 1")
        self.assertEqual(NamingConventionForm(instance=convention)["number_padding"].initial, 2)

    def test_import_ambiguous_device_type_slug_is_a_row_error(self):
        rows = (
            self.csv_data[0],
            "Ambiguous,static,name,AMB,,dup,",
        )
        response = self._import_response(rows)
        self.assertHttpStatus(response, 200)
        self.assertIn("device_type", str(response.context["form"].errors))
        self.assertFalse(NamingConvention.objects.filter(name="Ambiguous").exists())

    def test_list_renders_declared_actions_only(self):
        self.add_permissions(
            "netbox_naming.view_namingconvention",
            "netbox_naming.add_namingconvention",
            "netbox_naming.delete_namingconvention",
            "netbox_naming.change_namingconvention",
        )
        content = self.client.get(self._get_url("list")).content.decode()
        self.assertIn(self._get_url("add"), content)
        self.assertIn(self._get_url("bulk_import"), content)
        self.assertNotIn("bulk_edit", content)
        self.assertNotIn("bulk_rename", content)
        self.assertNotIn("Rename Selected", content)
        self.assertNotIn("Edit Selected", content)


class NameReplacementViewTestCase(
    ViewTestCases.GetObjectViewTestCase,
    ViewTestCases.GetObjectChangelogViewTestCase,
    ViewTestCases.CreateObjectViewTestCase,
    ViewTestCases.EditObjectViewTestCase,
    ViewTestCases.DeleteObjectViewTestCase,
    ViewTestCases.ListObjectsViewTestCase,
    ViewTestCases.BulkImportObjectsViewTestCase,
    ViewTestCases.BulkDeleteObjectsViewTestCase,
):
    model = NameReplacement

    def _get_base_url(self):
        return "plugins:netbox_naming:namereplacement_{}"

    @classmethod
    def setUpTestData(cls):
        for i in range(1, 4):
            NameReplacement.objects.create(sources=[f"src{i}a", f"src{i}b"], replacement=f"rep{i}")
        cls.form_data = {
            "sources": "isaciil1\nisaciig",
            "replacement": "isac-ii",
            "description": "Two to one",
            "tags": [],
        }
        cls.csv_data = (
            "sources,replacement",
            '"imp1a,imp1b",import-1',
            "imp2a,import-2",
            '"imp3a,imp3b",import-3',
        )
        cls.csv_update_data = (
            "id,description",
            *(f"{pk},Updated {pk}" for pk in NameReplacement.objects.values_list("pk", flat=True)),
        )

    def assertInstanceEqual(self, instance, data, **kwargs):
        # The form posts `sources` one per line; NetBox's model_to_dict renders the array comma-joined.
        super().assertInstanceEqual(instance, {**data, "sources": data["sources"].replace("\n", ",")}, **kwargs)

    def test_detail_shows_sources_comma_separated(self):
        self.add_permissions("netbox_naming.view_namereplacement")
        instance = NameReplacement.objects.get(replacement="rep1")
        self.assertHttpStatus(self.client.get(instance.get_absolute_url()), 200)
        self.assertIn("src1a, src1b", self.client.get(instance.get_absolute_url()).content.decode())

    def test_form_drops_blank_lines(self):
        form = NameReplacementForm(
            data={"sources": "isaciil1\r\n\r\nisaciig\r\n\n", "replacement": "isac-ii"}
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().sources, ["isaciil1", "isaciig"])

    def test_form_renders_one_source_per_line(self):
        instance = NameReplacement.objects.get(replacement="rep1")
        html = str(NameReplacementForm(instance=instance)["sources"])
        self.assertIn("src1a\nsrc1b", html)

    def test_form_rejects_all_blank_sources(self):
        form = NameReplacementForm(data={"sources": "\n\n", "replacement": "x"})
        self.assertFalse(form.is_valid())
        self.assertIn("sources", form.errors)

    def test_form_rejects_cross_row_clash(self):
        form = NameReplacementForm(data={"sources": "SRC1A", "replacement": "x"})
        self.assertFalse(form.is_valid())
        self.assertIn("sources", form.errors)


class NamingMenuTest(ModelViewTestCase):
    """Menu item visibility, driven by the `view_namingconvention` permission."""

    model = NamingConvention

    def _menu_html(self):
        return self.client.get(reverse("home")).content.decode()

    @override_settings(EXEMPT_VIEW_PERMISSIONS=[])
    def test_menu_hidden_without_permission(self):
        html = self._menu_html()
        self.assertNotIn("Naming Conventions", html)

    @override_settings(EXEMPT_VIEW_PERMISSIONS=[])
    def test_menu_visible_with_permission(self):
        self.add_permissions("netbox_naming.view_namingconvention")
        html = self._menu_html()
        self.assertIn("Naming Conventions", html)
        self.assertIn(reverse("plugins:netbox_naming:namingconvention_list"), html)

    @override_settings(EXEMPT_VIEW_PERMISSIONS=[])
    def test_replacements_menu_follows_its_own_permission(self):
        self.assertNotIn("Name Replacements", self._menu_html())
        self.add_permissions("netbox_naming.view_namereplacement")
        html = self._menu_html()
        self.assertIn("Name Replacements", html)
        self.assertIn(reverse("plugins:netbox_naming:namereplacement_list"), html)
