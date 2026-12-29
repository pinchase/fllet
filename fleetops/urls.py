from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.auth import views as auth_views
from django.urls import include, path

from .views import FleetLoginView
from dashboard.views import home


urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("login/", FleetLoginView.as_view(template_name="registration/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("", home, name="home"),
    path("dashboard/", include("dashboard.urls")),
    path("personnel/", include("personnel.urls")),
    path("vehicles/", include("vehicles.urls")),
    path("mileage/", include("mileage.urls")),
    path("fuel/", include("fuel.urls")),
    path("deliveries/", include("deliveries.urls")),
    path("maintenance/", include("maintenance.urls")),
    path("imports/", include("imports.urls")),
    path("reports/", include("reports.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
