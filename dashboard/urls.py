from django.urls import path

from .views import dashboard, upcoming

urlpatterns = [path("", dashboard, name="dashboard"), path("upcoming/", upcoming, name="upcoming")]
