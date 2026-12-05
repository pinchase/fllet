from django.urls import path

from . import views

app_name = "deliveries"
urlpatterns = [
    path("", views.delivery_list, name="list"),
    path("new/", views.delivery_create, name="create"),
    path("<int:pk>/edit/", views.delivery_update, name="update"),
]
