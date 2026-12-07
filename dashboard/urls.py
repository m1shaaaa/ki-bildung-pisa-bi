"""URL routes for the Django BI Dashboard & REST JSON API."""
from django.urls import path

from . import views

urlpatterns = [
    path("", views.index, name="dashboard-index"),
    path("favicon.ico", views.favicon, name="favicon"),
    path("api/meta", views.api_meta, name="api-meta"),
    path("api/overview", views.api_overview, name="api-overview"),
    path("api/ai-education", views.api_ai_education, name="api-ai-education"),
    path("api/theses", views.api_theses, name="api-theses"),
    path("api/drilldown", views.api_drilldown, name="api-drilldown"),
    path("api/compare", views.api_compare, name="api-compare"),
    path("api/predictions", views.api_predictions, name="api-predictions"),
    path("api/whatif", views.api_whatif, name="api-whatif"),
    path("api/data-model", views.api_data_model, name="api-data-model"),
    path("api/table/<str:table_name>", views.api_table_preview, name="api-table-preview"),
    path("api/export/<str:table_name>.csv", views.api_export_csv, name="api-export-csv"),
]
