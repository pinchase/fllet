from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from audit.models import SystemConfiguration
from .services import build_dashboard, management_alerts, selected_period
from vehicles.models import Vehicle
from vehicles.services import generate_due_alerts, upcoming_items
from fleetops.permissions import ADMIN_GROUPS, role_required


def home(request):
    return render(request, "home.html")


@login_required
@role_required(ADMIN_GROUPS)
def dashboard(request):
    start, end, period_label = selected_period(request.GET)
    data = build_dashboard(start, end)
    alerts = generate_due_alerts() + management_alerts(data)
    return render(request, "dashboard/index.html", {"data": data, "alerts": alerts, "start": start, "end": end, "period_label": period_label, "chart_data": data["trend"]})


@login_required
@role_required(ADMIN_GROUPS)
def upcoming(request):
    vehicle_id = request.GET.get("vehicle") or None
    item_type = request.GET.get("type") or None
    generate_due_alerts()
    configuration = SystemConfiguration.get_solo()
    return render(request, "dashboard/upcoming.html", {"items": upcoming_items(vehicle_id=vehicle_id, item_type=item_type), "vehicles": Vehicle.objects.all(), "vehicle_id": vehicle_id or "", "item_type": item_type or "", "configuration": configuration})
