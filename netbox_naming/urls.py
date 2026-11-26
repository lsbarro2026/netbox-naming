from django.urls import include, path
from utilities.urls import get_model_urls

from . import views  # noqa: F401  (registers the model views)

app_name = "netbox_naming"

urlpatterns = [
    path("generate/", views.GenerateNamesView.as_view(), name="generate"),
    path("backup/", views.BackupView.as_view(), name="backup"),
    path("backup/export/", views.BackupExportView.as_view(), name="backup_export"),
    path("inventory/",views.NameInventoryListView.as_view(), name="inventory"),
    path("namingconvention/", include(get_model_urls("netbox_naming", "namingconvention", detail=False))),
    path(
        "namingconvention/<int:pk>/",
        include(get_model_urls("netbox_naming", "namingconvention")),
    ),
    path("namereplacement/", include(get_model_urls("netbox_naming", "namereplacement", detail=False))),
    path(
        "namereplacement/<int:pk>/",
        include(get_model_urls("netbox_naming", "namereplacement")),
    ),
    path("preview/", views.TemplatePreviewView.as_view(), name="namingconvention_preview"),
]
