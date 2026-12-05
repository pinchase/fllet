from django.urls import path

from . import views

app_name = "mileage"
urlpatterns = [
    path("", views.mileage_list, name="list"),
    path("new/", views.mileage_create, name="create"),
    path("<int:pk>/edit/", views.mileage_update, name="update"),
]
