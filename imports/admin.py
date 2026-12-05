from django.contrib import admin

from .models import ImportBatch


@admin.register(ImportBatch)
class ImportBatchAdmin(admin.ModelAdmin):
    list_display = ("created_at", "import_type", "status", "total_rows", "imported_rows", "uploaded_by")
    readonly_fields = ("created_at", "errors")
