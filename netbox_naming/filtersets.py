import django_filters
from dcim.models import DeviceRole, DeviceType
from django.db.models import CharField, F, Func, Q, Value
from netbox.filtersets import PrimaryModelFilterSet
from utilities.filters import MultiValueCharFilter, TreeNodeMultipleChoiceFilter
from utilities.filtersets import register_filterset

from .choices import CounterScopeChoices, KindChoices, TargetFieldChoices
from .models import NameReplacement, NamingConvention

__all__ = ("NameReplacementFilterSet", "NamingConventionFilterSet")


@register_filterset
class NamingConventionFilterSet(PrimaryModelFilterSet):
    kind = django_filters.MultipleChoiceFilter(choices=KindChoices, distinct=False)
    target_field = django_filters.MultipleChoiceFilter(choices=TargetFieldChoices, distinct=False)
    counter_scope = django_filters.MultipleChoiceFilter(choices=CounterScopeChoices, distinct=False)
    # DeviceRole is a tree, so (as on dcim's device filterset) a role filter includes descendants
    role_id = TreeNodeMultipleChoiceFilter(
        field_name="role",
        queryset=DeviceRole.objects.all(),
        lookup_expr="in",
        label="Device role (ID)",
    )
    role = TreeNodeMultipleChoiceFilter(
        field_name="role",
        queryset=DeviceRole.objects.all(),
        lookup_expr="in",
        to_field_name="slug",
        label="Device role (slug)",
    )
    device_type_id = django_filters.ModelMultipleChoiceFilter(
        queryset=DeviceType.objects.all(),
        distinct=False,
        label="Device type (ID)",
    )
    device_type = django_filters.ModelMultipleChoiceFilter(
        field_name="device_type__slug",
        queryset=DeviceType.objects.all(),
        to_field_name="slug",
        distinct=False,
        label="Device type (slug)",
    )

    class Meta:
        model = NamingConvention
        fields = (
            "id",
            "name",
            "template",
            "number_start",
            "number_step",
            "tail_max_length",
            "description",
        )

    def search(self, queryset, name, value):
        if not value.strip():
            return queryset
        return queryset.filter(
            Q(name__icontains=value) | Q(template__icontains=value) | Q(description__icontains=value)
        )


def _with_sources_text(queryset):
    # Django has no array icontains and Postgres lower() takes no array, so match on the joined text
    if "sources_text" in queryset.query.annotations:
        return queryset
    return queryset.annotate(
        sources_text=Func(F("sources"), Value("\n"), function="array_to_string", output_field=CharField())
    )


@register_filterset
class NameReplacementFilterSet(PrimaryModelFilterSet):
    # Substring, not exact, because that is how the engine matches
    source = MultiValueCharFilter(method="filter_source", label="Source (substring)")

    class Meta:
        model = NameReplacement
        fields = ("id", "replacement", "description")

    def filter_source(self, queryset, name, value):
        if not value:
            return queryset
        query = Q()
        for v in value:
            query |= Q(sources_text__icontains=v)
        return _with_sources_text(queryset).filter(query)

    def search(self, queryset, name, value):
        if not value.strip():
            return queryset
        return _with_sources_text(queryset).filter(
            Q(replacement__icontains=value)
            | Q(description__icontains=value)
            | Q(sources_text__icontains=value)
        )
