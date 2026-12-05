from django.urls import path

from . import views

app_name = "fuel"
urlpatterns = [
    path("", views.fuel_list, name="list"),
    path("new/", views.fuel_create, name="create"),
    path("<int:pk>/edit/", views.fuel_update, name="update"),
]
