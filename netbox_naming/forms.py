import json

from dcim.models import DeviceRole, DeviceType, Location, Manufacturer, Site
from django import forms
from django.contrib.postgres.forms import SimpleArrayField
from django.core.exceptions import ValidationError
from netbox.forms import PrimaryModelFilterSetForm, PrimaryModelForm, PrimaryModelImportForm
from utilities.forms.fields import (
    CSVChoiceField,
    CSVModelChoiceField,
    DynamicModelChoiceField,
    DynamicModelMultipleChoiceField,
    TagFilterField,
)
from utilities.forms.rendering import FieldSet

from .choices import CounterScopeChoices, KindChoices, TargetFieldChoices
from .exceptions import TemplateError
from .generator import MAX_COUNT
from .models import NameReplacement, NamingConvention
from .templating import MAX_NUMBER_WIDTH, NumberRun, parse_template
from .widgets import TemplateInput

__all__ = (
    "BackupRestoreForm",
    "GenerateForm",
    "NameReplacementFilterForm",
    "NameReplacementForm",
    "NameReplacementImportForm",
    "NamingConventionFilterForm",
    "NamingConventionForm",
    "NamingConventionImportForm",
)


class NamingConventionForm(PrimaryModelForm):
    role = DynamicModelChoiceField(queryset=DeviceRole.objects.all(), required=False)
    device_type = DynamicModelChoiceField(queryset=DeviceType.objects.all(), required=False)
    # Preview-only: never saved.
    preview_location = DynamicModelChoiceField(
        queryset=Location.objects.all(),
        required=False,
        label="Location",
        help_text="Gives the Site and Location tokens a value in the preview.",
    )
    preview_tail = forms.CharField(
        required=False, label="Sample tail", help_text="For custom-tail conventions."
    )
    # Form-only: edits the width of the template's '#' run, which stays the source of truth.
    number_padding = forms.IntegerField(
        required=False,
        min_value=1,
        max_value=MAX_NUMBER_WIDTH,
        label="Padding",
        help_text="Digits in the number; sets the length of the template's <code>#</code> run.",
    )

    fieldsets = (
        FieldSet("name", "kind", "target_field", "template", "description", "owner", "tags", name="Convention"),
        FieldSet("role", "device_type", name="Applies to"),
        FieldSet(
            "counter_scope", "number_start", "number_step", "number_padding", name="Numbering"
        ),
        FieldSet("tail_max_length", name="Tail"),
        FieldSet("preview_location", "preview_tail", name="Preview"),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["template"].widget.attrs["data-pk"] = self.instance.pk
        try:
            runs = [
                p for p in parse_template(self.instance.template or "") if isinstance(p, NumberRun)
            ]
        except TemplateError:
            runs = []
        if runs:
            self.fields["number_padding"].initial = runs[0].width

    def clean(self):
        super().clean()
        cleaned = self.cleaned_data
        # The script hides these for other kinds, so a stale hidden value must not block the save.
        kind = cleaned.get("kind")
        if kind != KindChoices.NUMBERED:
            cleaned["number_start"] = cleaned["number_step"] = 1
        if kind != KindChoices.TAIL:
            cleaned["tail_max_length"] = None
        return cleaned

    class Meta:
        model = NamingConvention
        fields = (
            "name",
            "kind",
            "target_field",
            "template",
            "role",
            "device_type",
            "counter_scope",
            "number_start",
            "number_step",
            "tail_max_length",
            "description",
            "owner",
            "comments",
            "tags",
        )
        widgets = {"template": TemplateInput}
        help_texts = {
            "kind": "Static: a fixed name. Numbered: includes one <code>#</code> run. "
            "Custom tail: ends in <code>{tail}</code>, typed by the user.",
            "target_field": "The device field this convention generates.",
            "template": "Tokens in braces, <code>#</code> for the number run; "
            "e.g. <code>{site}-AP-###</code>",
            "counter_scope": "Numbered conventions only: where the number counter restarts.",
            "number_start": "The first number handed out.",
            "number_step": "How far apart consecutive numbers are, e.g. 10 for 10, 20, 30.",
            "tail_max_length": "Custom-tail conventions only: the longest tail a user may type.",
        }


class NamingConventionFilterForm(PrimaryModelFilterSetForm):
    model = NamingConvention
    fieldsets = (
        FieldSet("q", "filter_id", "tag"),
        FieldSet("kind", "target_field", "counter_scope", name="Convention"),
        FieldSet("role_id", "device_type_id", name="Applies to"),
        FieldSet("owner_group_id", "owner_id", name="Ownership"),
    )
    kind = forms.MultipleChoiceField(choices=KindChoices, required=False)
    target_field = forms.MultipleChoiceField(choices=TargetFieldChoices, required=False)
    counter_scope = forms.MultipleChoiceField(choices=CounterScopeChoices, required=False)
    role_id = DynamicModelMultipleChoiceField(
        queryset=DeviceRole.objects.all(), required=False, label="Device role"
    )
    device_type_id = DynamicModelMultipleChoiceField(
        queryset=DeviceType.objects.all(), required=False, label="Device type"
    )
    tag = TagFilterField(model)


class NamingConventionImportForm(PrimaryModelImportForm):
    kind = CSVChoiceField(choices=KindChoices)
    target_field = CSVChoiceField(choices=TargetFieldChoices)
    counter_scope = CSVChoiceField(choices=CounterScopeChoices, required=False)
    role = CSVModelChoiceField(
        queryset=DeviceRole.objects.all(),
        to_field_name="slug",
        required=False,
        help_text="Slug of the device role",
    )
    device_type = CSVModelChoiceField(
        queryset=DeviceType.objects.all(),
        to_field_name="slug",
        required=False,
        help_text="Slug of the device type",
    )

    def clean_counter_scope(self):
        return self.cleaned_data["counter_scope"] or CounterScopeChoices.GLOBAL

    class Meta:
        model = NamingConvention
        fields = (
            "name",
            "kind",
            "target_field",
            "template",
            "role",
            "device_type",
            "counter_scope",
            "number_start",
            "number_step",
            "tail_max_length",
            "description",
            "owner",
            "comments",
            "tags",
        )


class NameReplacementForm(PrimaryModelForm):
    sources = SimpleArrayField(
        # Blank items pass here and are dropped by clean_sources; an all-blank list fails the model's blank check.
        forms.CharField(required=False),
        delimiter="\n",
        # Not ArrayWidget: SimpleArrayField already joins the list for display, and ArrayWidget would join it again.
        widget=forms.Textarea,
        help_text="One per line; each is replaced wherever it appears in a token value.",
    )

    fieldsets = (FieldSet("sources", "replacement", "description", "owner", "tags", name="Replacement"),)

    def clean_sources(self):
        # Blank lines (a trailing newline, the \r of \r\n) are not sources.
        return [s for s in (line.strip() for line in self.cleaned_data["sources"]) if s]

    class Meta:
        model = NameReplacement
        fields = ("sources", "replacement", "description", "owner", "comments", "tags")


class NameReplacementFilterForm(PrimaryModelFilterSetForm):
    model = NameReplacement
    fieldsets = (
        FieldSet("q", "filter_id", "tag"),
        FieldSet("owner_group_id", "owner_id", name="Ownership"),
    )
    tag = TagFilterField(model)


class NameReplacementImportForm(PrimaryModelImportForm):
    class Meta:
        model = NameReplacement
        fields = ("sources", "replacement", "description", "owner", "comments", "tags")


MAX_BACKUP_SIZE = 5 * 1024 * 1024


class BackupRestoreForm(forms.Form):
    file = forms.FileField(label="Backup file", help_text="A JSON file from Export.")

    def clean_file(self):
        upload = self.cleaned_data["file"]
        if upload.size > MAX_BACKUP_SIZE:
            raise ValidationError(f"The file is larger than {MAX_BACKUP_SIZE // (1024 * 1024)} MB.")
        try:
            return json.loads(upload.read())
        except (ValueError, RecursionError) as exc:  # bad JSON or UTF-8, or nested too deep
            raise ValidationError(f"The file is not valid JSON: {exc}") from exc


class GenerateForm(forms.Form):
    role = DynamicModelChoiceField(queryset=DeviceRole.objects.all(), required=False)
    manufacturer = DynamicModelChoiceField(
        queryset=Manufacturer.objects.all(),
        required=False,
        help_text="Narrows the Device type list.",
    )
    device_type = DynamicModelChoiceField(
        queryset=DeviceType.objects.all(),
        required=False,
        query_params={"manufacturer_id": "$manufacturer"},
    )
    site = DynamicModelChoiceField(
        queryset=Site.objects.all(),
        required=False,
        help_text="Gives the Site tokens a value, and narrows the Location list.",
    )
    location = DynamicModelChoiceField(
        queryset=Location.objects.all(),
        required=False,
        query_params={"site_id": "$site"},
        help_text="Gives the Site and Location tokens a value.",
    )
    tail = forms.CharField(required=False, help_text="For custom-tail conventions.")
    count = forms.IntegerField(min_value=1, max_value=MAX_COUNT, initial=5)

    fieldsets = (
        FieldSet("role", "manufacturer", "device_type", "site", "location", name="Applies to"),
        FieldSet("tail", "count", name="Options"),
    )

    def clean(self):
        cleaned = super().clean()
        site, location = cleaned.get("site"), cleaned.get("location")
        if site and location and location.site_id != site.pk:
            self.add_error("location", "This Location is not in the chosen Site.")
        if not cleaned.get("role") and not cleaned.get("device_type"):
            raise ValidationError("Pick a role or a device type.")
        return cleaned
