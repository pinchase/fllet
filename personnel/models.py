from django.core.validators import MaxLengthValidator
from django.db import models


class StaffMember(models.Model):
    class Role(models.TextChoices):
        ADMINISTRATOR = "administrator", "Administrator"
        MANAGEMENT = "management", "Management"
        OPERATIONS = "operations", "Operations Officer"
        DATA_ENTRY = "data_entry", "Data Entry Officer"
        VIEWER = "viewer", "Viewer"
        DRIVER = "driver", "Driver"
        ORDER_BOOKER = "order_booker", "Order Booker"
        VAN_SALES = "van_sales", "Van Sales Representative"
        DELIVERY = "delivery", "Delivery Personnel"

    class EmploymentStatus(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
        ON_LEAVE = "on_leave", "On leave"

    full_name = models.CharField(max_length=160)
    staff_identifier = models.CharField(max_length=64, unique=True, null=True, blank=True)
    contact_information = models.CharField(max_length=160, blank=True)
    operational_role = models.CharField(max_length=32, choices=Role.choices)
    employment_status = models.CharField(max_length=16, choices=EmploymentStatus.choices, default=EmploymentStatus.ACTIVE)
    notes = models.TextField(blank=True, validators=[MaxLengthValidator(2000)])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["full_name"]
        indexes = [models.Index(fields=["employment_status", "operational_role"])]

    def __str__(self):
        return self.full_name
