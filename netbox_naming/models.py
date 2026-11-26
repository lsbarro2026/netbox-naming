from core.models import ObjectType
from dcim.models import Device
from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from extras.models import CustomField
from netbox.models import PrimaryModel

from .choices import CounterScopeChoices, KindChoices, TargetFieldChoices
from .exceptions import TemplateError
from .templating import TAIL, NumberRun, Token, cf_token_names, parse_template

__all__ = ("NameReplacement", "NamingConvention", "NamingCounter")


def _owner_fk():
    """NetBox 4.7's `OwnerMixin.owner`, declared here so 4.6 (no `related_name="+"`) has the same
    migration state; `test_migrations` keeps `makemigrations --check` clean on both."""
    return models.ForeignKey(
        to="users.Owner",
        on_delete=models.PROTECT,
        related_name="+",
        blank=True,
        null=True,
    )


def _referenced_fields(parts):
    """Target fields (`name`, `asset_tag`) that a parsed template references."""
    return {p.name for p in parts if isinstance(p, Token) and p.name in TargetFieldChoices.values()}


class NamingConvention(PrimaryModel):
    name = models.CharField(max_length=100, unique=True)
    kind = models.CharField(max_length=20, choices=KindChoices)
    target_field = models.CharField(max_length=20, choices=TargetFieldChoices)
    template = models.CharField(max_length=200)
    role = models.ForeignKey(
        to="dcim.DeviceRole",
        on_delete=models.PROTECT,
        related_name="+",
        blank=True,
        null=True,
    )
    device_type = models.ForeignKey(
        to="dcim.DeviceType",
        on_delete=models.PROTECT,
        related_name="+",
        blank=True,
        null=True,
    )
    counter_scope = models.CharField(
        max_length=20,
        choices=CounterScopeChoices,
        default=CounterScopeChoices.GLOBAL,
        help_text="Only meaningful for numbered conventions",
    )
    # blank: an import row or API call that omits them gets the default.
    number_start = models.PositiveIntegerField(
        default=1,
        blank=True,
        validators=[MinValueValidator(1)],
        help_text="Only meaningful for numbered conventions",
    )
    number_step = models.PositiveIntegerField(
        default=1,
        blank=True,
        validators=[MinValueValidator(1)],
        help_text="Only meaningful for numbered conventions",
    )
    tail_max_length = models.PositiveSmallIntegerField(
        blank=True,
        null=True,
        help_text="Only meaningful for custom-tail conventions",
    )
    owner = _owner_fk()

    class Meta:
        ordering = ("name",)
        constraints = (
            models.CheckConstraint(
                condition=Q(role__isnull=False) | Q(device_type__isnull=False),
                name="%(app_label)s_%(class)s_role_or_device_type",
            ),
            models.UniqueConstraint(
                fields=("target_field", "role", "device_type"),
                name="%(app_label)s_%(class)s_unique_slot",
                nulls_distinct=False,
            ),
        )

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()

        if self.role_id is None and self.device_type_id is None:
            raise ValidationError("A convention must name a device role, a device type, or both.")

        try:
            parts = parse_template(self.template)
        except TemplateError as exc:
            raise ValidationError({"template": str(exc)}) from exc

        self._check_kind(parts)

        referenced = _referenced_fields(parts)
        if self.target_field in referenced:
            raise ValidationError(
                {
                    "template": f"The template cannot reference its own target field {{{self.target_field}}}."
                }
            )

        self._check_custom_fields(parts)
        self._check_cycle(referenced)

        if self.tail_max_length is not None and self.kind != KindChoices.TAIL:
            raise ValidationError(
                {
                    "tail_max_length": "A maximum tail length applies only to custom-tail conventions."
                }
            )
        if self.kind != KindChoices.NUMBERED:
            for name in ("number_start", "number_step"):
                if getattr(self, name) != 1:
                    raise ValidationError({name: "Applies only to numbered conventions."})

    def _check_kind(self, parts):
        runs = sum(isinstance(p, NumberRun) for p in parts)
        ends_in_tail = parts[-1] == Token(TAIL)
        if self.kind == KindChoices.NUMBERED:
            if runs != 1:
                raise ValidationError(
                    {"template": "A numbered convention needs exactly one '#' run in its template."}
                )
            width = next(p.width for p in parts if isinstance(p, NumberRun))
            if self.number_start is not None and self.number_start >= 10**width:
                raise ValidationError(
                    {"number_start": f"No {width}-digit number starts at {self.number_start}."}
                )
        elif self.kind == KindChoices.TAIL:
            if runs or not ends_in_tail:
                raise ValidationError(
                    {"template": "A custom-tail convention must end in {tail} and have no '#' run."}
                )
        elif runs or Token(TAIL) in parts:
            raise ValidationError(
                {"template": "A static convention cannot contain a '#' run or {tail}."}
            )

    def _check_custom_fields(self, parts):
        names = cf_token_names(parts)
        if not names:
            return
        existing = set(
            CustomField.objects.filter(
                object_types=ObjectType.objects.get_for_model(Device)
            ).values_list("name", flat=True)
        )
        missing = [n for n in names if n not in existing]
        if missing:
            raise ValidationError(
                {
                    "template": f"No custom field on dcim.Device named: {', '.join(sorted(set(missing)))}."
                }
            )

    def _check_cycle(self, referenced):
        """Reject a dependency loop with the other target field's conventions.

        The engine picks the nested convention from the device's own role and type, which can be
        more specific than this convention's slot, so every convention whose slot could match the same
        devices is considered.
        """
        compatible = Q()
        if self.role_id:
            compatible &= Q(role__isnull=True) | Q(role_id=self.role_id)
        if self.device_type_id:
            compatible &= Q(device_type__isnull=True) | Q(device_type_id=self.device_type_id)
        for other_field in referenced:
            candidates = NamingConvention.objects.filter(
                compatible, target_field=other_field
            ).exclude(pk=self.pk)
            for other in candidates:
                try:
                    other_parts = parse_template(other.template)
                except TemplateError:
                    continue
                if self.target_field in _referenced_fields(other_parts):
                    raise ValidationError(
                        {
                            "template": f"Referencing {{{other_field}}} forms a cycle with "
                            f"convention '{other.name}', whose template references "
                            f"{{{self.target_field}}}."
                        }
                    )


class NameReplacement(PrimaryModel):
    replacement = models.CharField(max_length=100)
    sources = ArrayField(base_field=models.CharField(max_length=100))
    owner = _owner_fk()

    class Meta:
        ordering = ("replacement", "pk")

    def __str__(self):
        return f"{', '.join(self.sources)} → {self.replacement}"

    @property
    def sources_display(self):
        # attrs.ArrayAttr is missing on NetBox 4.6.0; "" renders as the placeholder.
        return ", ".join(self.sources or [])

    def clean(self):
        super().clean()

        # full_clean() runs clean() even when a field is missing, so `sources` can be None here.
        sources = self.sources or []
        if not self.replacement.strip():
            raise ValidationError({"replacement": "The replacement cannot be empty."})
        if any(not s.strip() for s in sources):
            raise ValidationError({"sources": "Sources cannot be empty."})

        folded = [s.lower() for s in sources]
        if len(set(folded)) != len(folded):
            raise ValidationError({"sources": "Sources must be unique, ignoring case."})

        for other in NameReplacement.objects.exclude(pk=self.pk):
            for source in other.sources:
                if source.lower() in folded:
                    raise ValidationError(
                        {"sources": f"'{source}' is already a source of replacement '{other}'."}
                    )


class NamingCounter(models.Model):
    scope_key = models.CharField(max_length=255, unique=True)
    last_value = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.scope_key}: {self.last_value}"
