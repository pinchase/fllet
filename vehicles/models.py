from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from personnel.models import StaffMember


class Vehicle(models.Model):
    class VehicleType(models.TextChoices):
        VAN = "van", "Van"
        LORRY = "lorry", "Lorry"
        CAR = "car", "Car"
        MOTORBIKE = "motorbike", "Motorbike"

    class WorkType(models.TextChoices):
        SALES = "sales", "Sales"
        DELIVERY = "delivery", "Delivery"
        BOTH = "both", "Sales and delivery"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
        MAINTENANCE = "maintenance", "Under maintenance"

    registration_number = models.CharField(max_length=32, unique=True)
    chassis_number = models.CharField(max_length=64, unique=True, null=True, blank=True)
    vehicle_type = models.CharField(max_length=16, choices=VehicleType.choices)
    work_type = models.CharField(max_length=16, choices=WorkType.choices)
    assigned_driver = models.ForeignKey(StaffMember, null=True, blank=True, on_delete=models.PROTECT, related_name="assigned_vehicles")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    tank_capacity_litres = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(Decimal("0.01"))])
    date_added = models.DateField(auto_now_add=True)
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["registration_number"]
        indexes = [models.Index(fields=["status", "vehicle_type"])]

    def clean(self):
        if self.assigned_driver and self.assigned_driver.employment_status != StaffMember.EmploymentStatus.ACTIVE:
            raise ValidationError({"assigned_driver": "The primary driver must be active."})

    def __str__(self):
        return self.registration_number

    @property
    def eligible_for_operations(self):
        return self.status == self.Status.ACTIVE


class VehicleAssignment(models.Model):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="assignments")
    staff_member = models.ForeignKey(StaffMember, on_delete=models.PROTECT, related_name="vehicle_assignments")
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    assignment_role = models.CharField(max_length=64, default="Primary driver")
    notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-start_date"]
        indexes = [models.Index(fields=["vehicle", "start_date"])]

    def clean(self):
        if self.end_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": "End date cannot precede start date."})


class ServiceSchedule(models.Model):
    vehicle = models.OneToOneField(Vehicle, on_delete=models.PROTECT, related_name="service_schedule")
    interval_kilometres = models.PositiveIntegerField(null=True, blank=True, validators=[MinValueValidator(1)])
    interval_days = models.PositiveIntegerField(null=True, blank=True, validators=[MinValueValidator(1)])
    last_service_date = models.DateField(null=True, blank=True)
    last_service_odometer = models.PositiveBigIntegerField(null=True, blank=True)
    next_due_date = models.DateField(null=True, blank=True, editable=False)
    next_due_odometer = models.PositiveBigIntegerField(null=True, blank=True, editable=False)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="service_schedule_submissions")
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["next_due_date"]), models.Index(fields=["vehicle", "next_due_date"])]
        constraints = [models.CheckConstraint(condition=models.Q(interval_kilometres__isnull=False) | models.Q(interval_days__isnull=False), name="service_schedule_has_interval")]

    def clean(self):
        if self.interval_kilometres is None and self.interval_days is None:
            raise ValidationError("Set a kilometre interval, a day interval, or both.")
        self.next_due_date = None
        self.next_due_odometer = None
        if self.last_service_date is None and self.last_service_odometer is None:
            return
        if self.last_service_date and self.interval_days:
            self.next_due_date = self.last_service_date + timedelta(days=self.interval_days)
        else:
            self.next_due_date = None
        if self.last_service_odometer is not None and self.interval_kilometres:
            self.next_due_odometer = self.last_service_odometer + self.interval_kilometres
        else:
            self.next_due_odometer = None

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Service schedule: {self.vehicle.registration_number}"


class ComplianceDocument(models.Model):
    class DocumentType(models.TextChoices):
        INSURANCE = "insurance", "Insurance"
        INSPECTION = "inspection", "Inspection"
        ROAD_LICENCE = "road_licence", "Road licence"
        DRIVERS_LICENCE = "drivers_licence", "Driver's licence"

    vehicle = models.ForeignKey(Vehicle, null=True, blank=True, on_delete=models.PROTECT, related_name="compliance_documents")
    staff_member = models.ForeignKey(StaffMember, null=True, blank=True, on_delete=models.PROTECT, related_name="compliance_documents")
    document_type = models.CharField(max_length=24, choices=DocumentType.choices)
    document_number = models.CharField(max_length=120)
    issue_date = models.DateField()
    expiry_date = models.DateField()
    file = models.FileField(upload_to="compliance/%Y/%m/", null=True, blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="compliance_submissions")
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["expiry_date"]), models.Index(fields=["vehicle", "expiry_date"]), models.Index(fields=["staff_member", "expiry_date"])]
        constraints = [models.CheckConstraint(condition=(models.Q(vehicle__isnull=False, staff_member__isnull=True) | models.Q(vehicle__isnull=True, staff_member__isnull=False)), name="compliance_document_one_owner")]

    def clean(self):
        if bool(self.vehicle_id) == bool(self.staff_member_id):
            raise ValidationError("A compliance document must belong to exactly one vehicle or driver.")
        if self.expiry_date < self.issue_date:
            raise ValidationError({"expiry_date": "Expiry date cannot precede issue date."})
        if self.document_type == self.DocumentType.DRIVERS_LICENCE and not self.staff_member_id:
            raise ValidationError({"staff_member": "A driver's licence must belong to a driver."})
        if self.document_type != self.DocumentType.DRIVERS_LICENCE and not self.vehicle_id:
            raise ValidationError({"vehicle": "This compliance document type must belong to a vehicle."})

    def __str__(self):
        owner = self.vehicle or self.staff_member
        return f"{owner}: {self.get_document_type_display()}"
