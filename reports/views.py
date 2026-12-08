from datetime import date

from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from vehicles.models import Vehicle
from personnel.models import StaffMember

from .services import REPORTS, export_response, report_rows
from fleetops.permissions import ADMIN_GROUPS, role_required


@login_required
@role_required(ADMIN_GROUPS)
def report_view(request):
    kind = request.GET.get("report", "mileage")
    if kind not in REPORTS:
        kind = "mileage"
    start = end = None
    try:
        if request.GET.get("start"):
            start = date.fromisoformat(request.GET["start"])
        if request.GET.get("end"):
            end = date.fromisoformat(request.GET["end"])
    except ValueError:
        start = end = None
    vehicle_id = request.GET.get("vehicle") or None
    driver_id = request.GET.get("driver") or None
    rows = report_rows(kind, start, end, vehicle_id, driver_id)
    if request.GET.get("export") in {"csv", "xlsx"}:
        return export_response(kind, rows, request.GET["export"] == "xlsx")
    return render(
        request,
        "reports/index.html",
        {
            "reports": REPORTS,
            "selected": kind,
            "headers": REPORTS[kind][1],
            "rows": rows,
            "vehicles": Vehicle.objects.all(),
            "drivers": StaffMember.objects.filter(employment_status=StaffMember.EmploymentStatus.ACTIVE),
            "start": request.GET.get("start", ""),
            "end": request.GET.get("end", ""),
            "vehicle_id": vehicle_id or "",
            "driver_id": driver_id or "",
        },
    )
