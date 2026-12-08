from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import redirect, render

from audit.services import record_change
from fleetops.permissions import ADMIN_GROUPS, EDIT_GROUPS, role_required

from .forms import ImportUploadForm
from .models import ImportBatch
from .services import REQUIRED_HEADERS, TEMPLATE_HEADERS, validate_and_import


@login_required
@role_required(EDIT_GROUPS)
def import_view(request):
    form = ImportUploadForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        uploaded_file = form.cleaned_data["uploaded_file"]
        import_type = form.cleaned_data["import_type"]
        batch = ImportBatch.objects.create(uploaded_file=uploaded_file, import_type=import_type, uploaded_by=request.user)
        uploaded_file.seek(0)
        total, imported, errors = validate_and_import(uploaded_file, import_type, request.user)
        batch.total_rows = total
        batch.imported_rows = imported
        batch.errors = errors
        batch.status = ImportBatch.Status.IMPORTED if not errors else ImportBatch.Status.FAILED
        batch.save(update_fields=["total_rows", "imported_rows", "errors", "status"])
        record_change(user=request.user, action="import", instance=batch, reason=f"{imported}/{total} rows imported")
        if errors:
            details = " ".join(errors[:5])
            if len(errors) > 5:
                details += f" Plus {len(errors) - 5} more error(s)."
            messages.error(request, f"Import rejected: {len(errors)} validation error(s). No rows were imported. {details}")
        else:
            messages.success(request, f"Imported {imported} row(s) successfully.")
        return redirect("imports:upload")
    return render(request, "imports/form.html", {"form": form})


@login_required
@role_required(ADMIN_GROUPS)
def import_history(request):
    return render(request, "imports/history.html", {"batches": ImportBatch.objects.select_related("uploaded_by")})


@login_required
@role_required(EDIT_GROUPS)
def template_download(request, import_type):
    headers = TEMPLATE_HEADERS.get(import_type, REQUIRED_HEADERS.get(import_type))
    if not headers:
        return HttpResponse("Unknown template", status=404)
    response = HttpResponse(",".join(sorted(headers)) + "\n", content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{import_type}-template.csv"'
    return response
