from django.contrib import admin

from .models import DeliveryRecord


@admin.register(DeliveryRecord)
class DeliveryRecordAdmin(admin.ModelAdmin):
    list_display = ("delivery_date", "vehicle", "actual_driver", "number_of_deliveries", "number_of_returns", "total_delivery_value")
    list_filter = ("delivery_date", "vehicle__vehicle_type")
    date_hierarchy = "delivery_date"
