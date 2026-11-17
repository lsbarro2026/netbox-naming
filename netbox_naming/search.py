from netbox.search import SearchIndex, register_search

from .models import NameReplacement, NamingConvention


@register_search
class NamingConventionIndex(SearchIndex):
    model = NamingConvention
    fields = (
        ("name", 100),
        ("template", 300),
        ("description", 500),
    )
    display_attrs = ("kind", "target_field", "role", "device_type")


@register_search
class NameReplacementIndex(SearchIndex):
    model = NameReplacement
    fields = (
        ("replacement", 100),
        ("sources", 100),
        ("description", 500),
    )
