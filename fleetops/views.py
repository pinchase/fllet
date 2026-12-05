from django.contrib.auth.views import LoginView
from django.urls import reverse


class FleetLoginView(LoginView):
    def get_success_url(self):
        redirect_to = self.get_redirect_url()
        if redirect_to:
            return redirect_to
        if self.request.user.is_superuser or self.request.user.groups.filter(name="Administrator").exists():
            return reverse("dashboard")
        return reverse("mileage:create")
