from django.contrib import admin

from .models import FuelTransaction


@admin.register(FuelTransaction)
class FuelTransactionAdmin(admin.ModelAdmin):
    list_display = ("refuelling_date", "vehicle", "fuel_station", "actual_operator", "additional_operator", "fuel_quantity_litres", "amount_paid", "cost_per_litre")
    list_filter = ("refuelling_date", "vehicle__vehicle_type", "fuel_station")
    search_fields = ("vehicle__registration_number", "vehicle__chassis_number", "fuel_station", "actual_operator__full_name", "additional_operator__full_name")
    list_select_related = ("vehicle", "actual_operator", "additional_operator")
    date_hierarchy = "refuelling_date"
