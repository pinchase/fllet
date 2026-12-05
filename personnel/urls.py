from django.urls import path

from . import views

app_name = "personnel"
urlpatterns = [
    path("", views.staff_list, name="list"),
    path("new/", views.staff_create, name="create"),
    path("<int:pk>/edit/", views.staff_update, name="update"),
]
