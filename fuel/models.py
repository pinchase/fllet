from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from personnel.models import StaffMember
from vehicles.models import Vehicle


class FuelTransaction(models.Model):
    refuelling_date = models.DateField()
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="fuel_transactions")
    fuel_quantity_litres = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    amount_paid = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0.00"))])
    fuel_station = models.CharField(max_length=160, blank=True)
    odometer_reading = models.PositiveBigIntegerField(null=True, blank=True)
    actual_operator = models.ForeignKey(StaffMember, null=True, blank=True, on_delete=models.PROTECT, related_name="fuel_transactions")
    additional_operator = models.ForeignKey(StaffMember, null=True, blank=True, on_delete=models.PROTECT, related_name="additional_fuel_transactions")
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="fuel_submissions")
    remarks = models.TextField(blank=True)
    is_anomalous = models.BooleanField(default=False)
    anomaly_reason = models.TextField(blank=True)
    anomaly_checked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-refuelling_date", "-created_at"]
        indexes = [models.Index(fields=["refuelling_date", "vehicle"]), models.Index(fields=["vehicle", "is_anomalous"])]

    def clean(self):
        if self.amount_paid < 0:
            raise ValidationError({"amount_paid": "Amount cannot be negative."})
        if self.actual_operator_id and self.actual_operator_id == self.additional_operator_id:
            raise ValidationError({"additional_operator": "Driver 2 cannot be the same as Driver 1."})
        if self.odometer_reading is not None and self.vehicle_id:
            previous = FuelTransaction.objects.filter(vehicle=self.vehicle).exclude(pk=self.pk).order_by("-refuelling_date", "-id").first()
            if previous and self.odometer_reading < previous.odometer_reading:
                raise ValidationError({"odometer_reading": "This reading is lower than the vehicle's latest recorded fuel reading."})

    @property
    def cost_per_litre(self):
        if not self.fuel_quantity_litres:
            return Decimal("0")
        return self.amount_paid / self.fuel_quantity_litres
