from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from vehicles.models import Vehicle


class MaintenanceRecord(models.Model):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="maintenance_records")
    date_sent_to_garage = models.DateField()
    date_returned = models.DateField(null=True, blank=True)
    mileage_before_repair = models.PositiveBigIntegerField(null=True, blank=True)
    mileage_after_repair = models.PositiveBigIntegerField(null=True, blank=True)
    amount_spent = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(Decimal("0.00"))])
    nature_of_repair = models.TextField()
    garage_service_provider = models.CharField(max_length=160, blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="maintenance_submissions")
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date_sent_to_garage", "vehicle__registration_number"]
        indexes = [models.Index(fields=["date_sent_to_garage", "date_returned"])]

    def clean(self):
        if self.date_returned and self.date_returned < self.date_sent_to_garage:
            raise ValidationError({"date_returned": "Return date cannot precede garage entry date."})
        if self.mileage_before_repair is not None and self.mileage_after_repair is not None and self.mileage_after_repair < self.mileage_before_repair:
            raise ValidationError({"mileage_after_repair": "Post-maintenance mileage cannot be lower than pre-maintenance mileage."})

    @property
    def duration_days(self):
        end_date = self.date_returned
        if not end_date:
            from django.utils import timezone
            end_date = timezone.localdate()
        return max((end_date - self.date_sent_to_garage).days, 0)

    @property
    def is_open(self):
        return self.date_returned is None
