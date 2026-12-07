from django.contrib import admin

from .models import DeliveryRecord, DispatchInvoice


@admin.register(DeliveryRecord)
class DeliveryRecordAdmin(admin.ModelAdmin):
    list_display = ("delivery_date", "vehicle", "actual_driver", "number_of_deliveries", "number_of_returns", "total_delivery_value")
    list_filter = ("delivery_date", "vehicle__vehicle_type")
    date_hierarchy = "delivery_date"


@admin.register(DispatchInvoice)
class DispatchInvoiceAdmin(admin.ModelAdmin):
    list_display = ("invoice_number", "invoice_date", "customer", "vehicle", "invoice_value", "status")
    list_filter = ("status", "invoice_date", "region", "vehicle")
    search_fields = ("invoice_number", "customer", "vehicle__registration_number", "route")
