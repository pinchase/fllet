from django import forms

from personnel.models import StaffMember
from vehicles.models import Vehicle

from .models import FuelTransaction


class FuelTransactionForm(forms.ModelForm):
    class Meta:
        model = FuelTransaction
        fields = ["refuelling_date", "vehicle", "fuel_station", "fuel_quantity_litres", "amount_paid", "odometer_reading", "actual_operator", "additional_operator", "remarks"]
        widgets = {"refuelling_date": forms.DateInput(attrs={"type": "date"}), "remarks": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        instance = kwargs.get("instance")
        super().__init__(*args, **kwargs)
        self.fields["vehicle"].queryset = Vehicle.objects.filter(status=Vehicle.Status.ACTIVE)
        if instance and instance.vehicle_id:
            self.fields["vehicle"].queryset = Vehicle.objects.filter(pk=instance.vehicle_id) | self.fields["vehicle"].queryset
        active_staff = StaffMember.objects.filter(employment_status=StaffMember.EmploymentStatus.ACTIVE)
        for field_name in ("actual_operator", "additional_operator"):
            current_id = getattr(instance, f"{field_name}_id", None) if instance else None
            queryset = active_staff
            if current_id:
                queryset = StaffMember.objects.filter(pk=current_id) | queryset
            self.fields[field_name].queryset = queryset.distinct()

    def clean(self):
        cleaned = super().clean()
        quantity = cleaned.get("fuel_quantity_litres")
        amount = cleaned.get("amount_paid")
        if quantity is not None and quantity <= 0:
            self.add_error("fuel_quantity_litres", "Fuel quantity must be greater than zero.")
        if amount is not None and amount < 0:
            self.add_error("amount_paid", "Amount paid cannot be negative.")
        primary = cleaned.get("actual_operator")
        additional = cleaned.get("additional_operator")
        if primary and additional and primary.pk == additional.pk:
            self.add_error("additional_operator", "Driver 2 cannot be the same as Driver 1.")
        return cleaned
