"""URL routes for the Worldmap BI Lite Django application."""
from django.urls import path

from . import views

urlpatterns = [
    path("", views.index, name="worldmap-index"),
    path("favicon.ico", views.favicon, name="favicon"),
    path("api/meta", views.api_meta, name="api-meta"),
    path("api/worldmap", views.api_worldmap, name="api-worldmap"),
]
