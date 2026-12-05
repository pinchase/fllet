from django.contrib import admin

from .models import MaintenanceRecord


@admin.register(MaintenanceRecord)
class MaintenanceRecordAdmin(admin.ModelAdmin):
    list_display = ("vehicle", "date_sent_to_garage", "date_returned", "duration_days", "amount_spent", "is_open")
    list_filter = ("date_sent_to_garage", "date_returned")
    date_hierarchy = "date_sent_to_garage"
