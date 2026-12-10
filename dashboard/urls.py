from django.urls import path

from .views import dashboard, field_entry, operations_queue, operations_queue_action, upcoming

urlpatterns = [
    path("entry/", field_entry, name="field_entry"),
    path("", dashboard, name="dashboard"),
    path("upcoming/", upcoming, name="upcoming"),
    path("operations/", operations_queue, name="operations_queue"),
    path("operations/<int:alert_id>/", operations_queue_action, name="operations_queue_action"),
]
