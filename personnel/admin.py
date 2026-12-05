from django.contrib import admin

from .models import StaffMember


@admin.register(StaffMember)
class StaffMemberAdmin(admin.ModelAdmin):
    list_display = ("full_name", "staff_identifier", "operational_role", "employment_status")
    list_filter = ("operational_role", "employment_status")
    search_fields = ("full_name", "staff_identifier")
