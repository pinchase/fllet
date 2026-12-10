from django.contrib import admin

from .models import ComplianceDocument, ServiceSchedule, Vehicle, VehicleAssignment


@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):
    list_display = ("registration_number", "chassis_number", "vehicle_type", "work_type", "status", "assigned_driver", "tank_capacity_litres")
    list_filter = ("vehicle_type", "work_type", "status")
    search_fields = ("registration_number", "chassis_number", "assigned_driver__full_name")


@admin.register(VehicleAssignment)
class VehicleAssignmentAdmin(admin.ModelAdmin):
    list_display = ("vehicle", "staff_member", "start_date", "end_date", "assignment_role")


@admin.register(ServiceSchedule)
class ServiceScheduleAdmin(admin.ModelAdmin):
    list_display = ("vehicle", "interval_kilometres", "interval_days", "last_service_date", "next_due_date", "next_due_odometer")
    list_filter = ("next_due_date",)
    search_fields = ("vehicle__registration_number",)


@admin.register(ComplianceDocument)
class ComplianceDocumentAdmin(admin.ModelAdmin):
    list_display = ("document_type", "vehicle", "staff_member", "document_number", "expiry_date")
    list_filter = ("document_type", "expiry_date")
    search_fields = ("document_number", "vehicle__registration_number", "staff_member__full_name")
