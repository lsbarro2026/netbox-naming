from netbox.api.viewsets import NetBoxModelViewSet

from .. import filtersets
from ..models import NameReplacement, NamingConvention
from .serializers import NameReplacementSerializer, NamingConventionSerializer


class NamingConventionViewSet(NetBoxModelViewSet):
    queryset = NamingConvention.objects.select_related("role", "device_type")
    serializer_class = NamingConventionSerializer
    filterset_class = filtersets.NamingConventionFilterSet


class NameReplacementViewSet(NetBoxModelViewSet):
    queryset = NameReplacement.objects.all()
    serializer_class = NameReplacementSerializer
    filterset_class = filtersets.NameReplacementFilterSet
