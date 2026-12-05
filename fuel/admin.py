from django.contrib import admin

from .models import FuelTransaction


@admin.register(FuelTransaction)
class FuelTransactionAdmin(admin.ModelAdmin):
    list_display = ("refuelling_date", "vehicle", "fuel_quantity_litres", "amount_paid", "cost_per_litre")
    list_filter = ("refuelling_date", "vehicle__vehicle_type")
    date_hierarchy = "refuelling_date"
