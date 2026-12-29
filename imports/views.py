import re

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from audit.services import record_change
from fleetops.permissions import ADMIN_GROUPS, EDIT_GROUPS, role_required

from .forms import ImportUploadForm
from .legacy import legacy_preview_rows
from .models import ImportBatch
from .services import REQUIRED_HEADERS, TEMPLATE_HEADERS, rows_from_upload, validate_and_import


def _preview_batch(request, batch):
    with batch.uploaded_file.open("rb") as source:
        total, valid_rows, errors = validate_and_import(source, batch.import_type, request.user, commit=False)
        if batch.import_type == "vans_dispatch":
            legacy_rows, _ = legacy_preview_rows(source)
            rows = [{"source_sheet": item["source_sheet"], "source_row": item["source_row"], **item["cells"]} for item in legacy_rows]
        else:
            rows = rows_from_upload(source)

    batch.total_rows = total
    batch.imported_rows = 0
    batch.errors = errors
    batch.status = ImportBatch.Status.FAILED if errors else ImportBatch.Status.VALIDATED
    batch.save(update_fields=["total_rows", "imported_rows", "errors", "status"])

    row_errors = {}
    global_errors = []
    for error in errors:
        match = re.match(r"Row (\d+):\s*(.*)", error)
        if match:
            row_errors[int(match.group(1))] = match.group(2)
        else:
            global_errors.append(error)

    headers = list(rows[0]) if rows else []
    global_error_summary = "; ".join(global_errors)
    preview_rows = [
        {
            "number": f"{row.get('source_sheet', '')} {row.get('source_row', index + 2)}" if batch.import_type == "vans_dispatch" else index + 2,
            "cells": [row.get(header, "") for header in headers],
            "error": row_errors.get(index + 2, global_error_summary),
        }
        for index, row in enumerate(rows[:50])
    ]
    invalid_rows = total - valid_rows
    if global_errors:
        invalid_rows = total
    return render(request, "imports/preview.html", {
        "batch": batch,
        "headers": headers,
        "preview_rows": preview_rows,
        "total_rows": total,
        "valid_rows": valid_rows,
        "invalid_rows": invalid_rows,
        "global_errors": global_errors,
        "has_errors": bool(errors),
        "has_more_rows": total > len(preview_rows),
    })


@login_required
@role_required(EDIT_GROUPS)
def import_view(request):
    if request.method == "POST" and request.POST.get("action") == "confirm":
        batch = get_object_or_404(ImportBatch, pk=request.POST.get("batch_id"), uploaded_by=request.user)
        if batch.status != ImportBatch.Status.VALIDATED:
            messages.error(request, "This batch is not ready to import. Review the file and upload it again after correcting errors.")
            return redirect("imports:upload")
        with batch.uploaded_file.open("rb") as source:
            total, imported, errors = validate_and_import(source, batch.import_type, request.user)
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
            messages.error(request, f"Import cancelled: validation found {len(errors)} error(s). No rows were imported. {details}")
        else:
            messages.success(request, f"Imported {imported} row(s) successfully.")
        return redirect("imports:upload")

    form = ImportUploadForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        uploaded_file = form.cleaned_data["uploaded_file"]
        import_type = form.cleaned_data["import_type"]
        batch = ImportBatch.objects.create(uploaded_file=uploaded_file, import_type=import_type, uploaded_by=request.user)
        return _preview_batch(request, batch)
    return render(request, "imports/form.html", {"form": form})


@login_required
@role_required(ADMIN_GROUPS)
def import_history(request):
    return render(request, "imports/history.html", {"batches": ImportBatch.objects.select_related("uploaded_by")})


@login_required
@role_required(EDIT_GROUPS)
def template_download(request, import_type):
    if import_type == "vans_dispatch":
        template_path = settings.BASE_DIR / "docs" / "vans_dispatch_upload_template.xlsx"
        if not template_path.exists():
            return HttpResponse("Template is not available", status=404)
        return FileResponse(template_path.open("rb"), as_attachment=True, filename="vans_dispatch_upload_template.xlsx")
    headers = TEMPLATE_HEADERS.get(import_type, REQUIRED_HEADERS.get(import_type))
    if not headers:
        return HttpResponse("Unknown template", status=404)
    response = HttpResponse(",".join(sorted(headers)) + "\n", content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{import_type}-template.csv"'
    return response
