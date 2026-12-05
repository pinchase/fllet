from django.urls import path

from . import views

app_name = "imports"
urlpatterns = [
    path("", views.import_view, name="upload"),
    path("history/", views.import_history, name="history"),
    path("template/<str:import_type>/", views.template_download, name="template"),
]
