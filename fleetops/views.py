from django.contrib.auth.views import LoginView
from django.urls import reverse

from .permissions import ADMIN_GROUPS, ENTRY_GROUPS, has_any_role


class FleetLoginView(LoginView):
    def get_success_url(self):
        redirect_to = self.get_redirect_url()
        if redirect_to:
            return redirect_to
        if has_any_role(self.request.user, ADMIN_GROUPS):
            return reverse("dashboard")
        if has_any_role(self.request.user, ENTRY_GROUPS):
            return reverse("field_entry")
        return reverse("mileage:create")
