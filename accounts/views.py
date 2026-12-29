from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import redirect, render

from audit.models import AuditLog
from fleetops.permissions import ADMIN_GROUPS, role_required

from .forms import AccountCreationForm


@login_required
@role_required(ADMIN_GROUPS)
def account_list(request):
    users = get_user_model().objects.prefetch_related("groups").order_by("username")
    return render(request, "accounts/list.html", {"accounts": users})


@login_required
@role_required(ADMIN_GROUPS)
def account_create(request):
    form = AccountCreationForm(request.POST or None)
    if form.is_valid():
        with transaction.atomic():
            user = form.save()
            AuditLog.objects.create(
                action="create",
                model_name="User",
                object_id=str(user.pk),
                user=request.user,
                reason="User account created",
                new_values={
                    "username": user.username,
                    "first_name": user.first_name,
                    "last_name": user.last_name,
                    "email": user.email,
                    "role": form.cleaned_data["role"],
                    "is_active": user.is_active,
                },
            )
        messages.success(request, f"Account for {user.username} created.")
        return redirect("accounts:list")
    return render(request, "accounts/form.html", {"form": form})
