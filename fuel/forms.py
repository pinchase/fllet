from django import forms

from vehicles.models import Vehicle

from .models import FuelTransaction


class FuelTransactionForm(forms.ModelForm):
    class Meta:
        model = FuelTransaction
        fields = ["refuelling_date", "vehicle", "fuel_quantity_litres", "amount_paid", "odometer_reading", "actual_operator", "remarks"]
        widgets = {"refuelling_date": forms.DateInput(attrs={"type": "date"}), "remarks": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        instance = kwargs.get("instance")
        super().__init__(*args, **kwargs)
        self.fields["vehicle"].queryset = Vehicle.objects.filter(status=Vehicle.Status.ACTIVE)
        if instance and instance.vehicle_id:
            self.fields["vehicle"].queryset = Vehicle.objects.filter(pk=instance.vehicle_id) | self.fields["vehicle"].queryset

    def clean(self):
        cleaned = super().clean()
        quantity = cleaned.get("fuel_quantity_litres")
        amount = cleaned.get("amount_paid")
        if quantity is not None and quantity <= 0:
            self.add_error("fuel_quantity_litres", "Fuel quantity must be greater than zero.")
        if amount is not None and amount < 0:
            self.add_error("amount_paid", "Amount paid cannot be negative.")
        return cleaned
