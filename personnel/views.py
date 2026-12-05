from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from audit.services import record_change, snapshot
from fleetops.permissions import ADMIN_GROUPS, EDIT_GROUPS, role_required

from .forms import StaffMemberForm
from .models import StaffMember


@login_required
@role_required(ADMIN_GROUPS)
def staff_list(request):
    query = request.GET.get("q", "").strip()
    staff = StaffMember.objects.all()
    if query:
        staff = staff.filter(full_name__icontains=query) | staff.filter(staff_identifier__icontains=query)
    return render(request, "personnel/list.html", {"staff_members": staff, "query": query})


@login_required
@role_required(EDIT_GROUPS)
def staff_create(request):
    form = StaffMemberForm(request.POST or None)
    if form.is_valid():
        staff = form.save()
        record_change(user=request.user, action="create", instance=staff)
        messages.success(request, "Personnel record created.")
        return redirect("personnel:create")
    return render(request, "personnel/form.html", {"form": form, "title": "Add personnel"})


@login_required
@role_required(ADMIN_GROUPS)
def staff_update(request, pk):
    staff = get_object_or_404(StaffMember, pk=pk)
    previous = snapshot(staff)
    form = StaffMemberForm(request.POST or None, instance=staff)
    if form.is_valid():
        staff = form.save()
        record_change(user=request.user, action="update", instance=staff, previous=previous)
        messages.success(request, "Personnel record updated.")
        return redirect("personnel:list")
    return render(request, "personnel/form.html", {"form": form, "title": "Update personnel"})
