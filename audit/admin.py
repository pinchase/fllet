from django.contrib import admin

from audit.services import record_change, snapshot

from .models import AuditLog, OperationalAlert, SystemConfiguration


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "action", "model_name", "object_id", "user")
    list_filter = ("action", "model_name")
    readonly_fields = ("created_at", "action", "model_name", "object_id", "user", "reason", "previous_values", "new_values")


@admin.register(SystemConfiguration)
class SystemConfigurationAdmin(admin.ModelAdmin):
    list_display = ("due_window_days", "due_window_kilometres", "fuel_anomaly_percentage", "updated_at", "updated_by")

    def save_model(self, request, obj, form, change):
        previous = snapshot(obj) if change else None
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)
        record_change(user=request.user, action="update" if change else "create", instance=obj, previous=previous, reason="System thresholds changed")


@admin.register(OperationalAlert)
class OperationalAlertAdmin(admin.ModelAdmin):
    list_display = ("title", "severity", "kind", "vehicle", "resolved", "last_seen")
    list_filter = ("severity", "kind", "resolved")
    search_fields = ("title", "message", "fingerprint")
    readonly_fields = ("fingerprint", "first_seen", "last_seen", "metadata")
