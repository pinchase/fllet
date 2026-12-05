from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from personnel.models import StaffMember
from vehicles.models import Vehicle


class DeliveryRecord(models.Model):
    delivery_date = models.DateField()
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="delivery_records")
    actual_driver = models.ForeignKey(StaffMember, null=True, blank=True, on_delete=models.PROTECT, related_name="delivery_records")
    number_of_deliveries = models.PositiveIntegerField(default=0)
    number_of_returns = models.PositiveIntegerField(default=0)
    total_quantity_delivered = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(Decimal("0.00"))])
    total_delivery_value = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(Decimal("0.00"))])
    shops_delivered = models.TextField(blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="delivery_submissions")
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-delivery_date", "vehicle__registration_number"]
        constraints = [models.UniqueConstraint(fields=["delivery_date", "vehicle"], name="unique_vehicle_delivery_date")]
        indexes = [models.Index(fields=["delivery_date", "vehicle"])]

    def clean(self):
        if self.number_of_returns > self.number_of_deliveries:
            raise ValidationError({"number_of_returns": "Returns cannot exceed deliveries."})
