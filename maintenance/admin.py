from django.contrib import admin

from .models import MaintenanceRecord


@admin.register(MaintenanceRecord)
class MaintenanceRecordAdmin(admin.ModelAdmin):
    list_display = ("vehicle", "service_type", "actual_operator", "additional_operator", "date_sent_to_garage", "date_returned", "duration_days", "amount_spent", "is_open")
    list_filter = ("service_type", "date_sent_to_garage", "date_returned")
    search_fields = ("vehicle__registration_number", "vehicle__chassis_number", "nature_of_repair", "garage_service_provider")
    list_select_related = ("vehicle", "actual_operator", "additional_operator")
    date_hierarchy = "date_sent_to_garage"
