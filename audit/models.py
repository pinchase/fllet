from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from decimal import Decimal


class AuditLog(models.Model):
    action = models.CharField(max_length=32)
    model_name = models.CharField(max_length=120)
    object_id = models.CharField(max_length=64)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    reason = models.TextField(blank=True)
    previous_values = models.JSONField(default=dict, blank=True)
    new_values = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["model_name", "object_id"]), models.Index(fields=["created_at"])]

    def __str__(self):
        return f"{self.action} {self.model_name} {self.object_id}"


class SystemConfiguration(models.Model):
    singleton_id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    due_window_days = models.PositiveIntegerField(default=30, validators=[MinValueValidator(1)])
    due_window_kilometres = models.PositiveIntegerField(default=1000, validators=[MinValueValidator(1)])
    fuel_anomaly_percentage = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("25.00"), validators=[MinValueValidator(Decimal("0.01"))])
    fuel_rolling_average_records = models.PositiveIntegerField(default=3, validators=[MinValueValidator(1)])
    high_return_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("20.00"), validators=[MinValueValidator(Decimal("0.01"))])
    maintenance_duration_days = models.PositiveIntegerField(default=7, validators=[MinValueValidator(1)])
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="configuration_updates")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "system configuration"
        verbose_name_plural = "system configuration"

    def clean(self):
        if self.fuel_anomaly_percentage > 1000:
            raise ValidationError({"fuel_anomaly_percentage": "The anomaly threshold must be 1,000% or lower."})

    @classmethod
    def get_solo(cls):
        configuration, _ = cls.objects.get_or_create(singleton_id=1)
        return configuration


class OperationalAlert(models.Model):
    class Severity(models.TextChoices):
        INFO = "info", "Information"
        WARNING = "warning", "Warning"
        DANGER = "danger", "Urgent"

    fingerprint = models.CharField(max_length=64, unique=True)
    kind = models.CharField(max_length=64)
    severity = models.CharField(max_length=16, choices=Severity.choices)
    title = models.CharField(max_length=180)
    message = models.TextField()
    vehicle = models.ForeignKey("vehicles.Vehicle", null=True, blank=True, on_delete=models.SET_NULL, related_name="operational_alerts")
    staff_member = models.ForeignKey("personnel.StaffMember", null=True, blank=True, on_delete=models.SET_NULL, related_name="operational_alerts")
    metadata = models.JSONField(default=dict, blank=True)
    first_seen = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(auto_now=True)
    resolved = models.BooleanField(default=False)

    class Meta:
        ordering = ["resolved", "-last_seen"]
        indexes = [models.Index(fields=["kind", "resolved"]), models.Index(fields=["vehicle", "last_seen"])]

    def __str__(self):
        return f"{self.title}: {self.fingerprint}"
