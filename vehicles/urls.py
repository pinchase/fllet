from django.urls import path

from . import views

app_name = "vehicles"
urlpatterns = [
    path("", views.vehicle_list, name="list"),
    path("new/", views.vehicle_create, name="create"),
    path("<int:pk>/edit/", views.vehicle_update, name="update"),
    path("schedules/", views.schedule_list, name="schedules"),
    path("schedules/new/", views.schedule_create, name="schedule-create"),
    path("schedules/<int:pk>/edit/", views.schedule_update, name="schedule-update"),
    path("compliance/", views.compliance_list, name="compliance"),
    path("compliance/new/", views.compliance_create, name="compliance-create"),
    path("compliance/<int:pk>/edit/", views.compliance_update, name="compliance-update"),
]
