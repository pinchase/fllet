from django.contrib import admin

from .models import MileageRecord


@admin.register(MileageRecord)
class MileageRecordAdmin(admin.ModelAdmin):
    list_display = ("vehicle", "recording_date", "session", "odometer_reading", "reading_status")
    list_filter = ("session", "reading_status", "recording_date")
    date_hierarchy = "recording_date"
