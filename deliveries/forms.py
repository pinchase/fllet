from django import forms

from vehicles.models import Vehicle

from .models import DeliveryRecord


class DeliveryRecordForm(forms.ModelForm):
    class Meta:
        model = DeliveryRecord
        fields = ["delivery_date", "vehicle", "actual_driver", "number_of_deliveries", "number_of_returns", "total_quantity_delivered", "total_delivery_value", "shops_delivered", "remarks"]
        widgets = {"delivery_date": forms.DateInput(attrs={"type": "date"}), "shops_delivered": forms.Textarea(attrs={"rows": 3}), "remarks": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        instance = kwargs.get("instance")
        super().__init__(*args, **kwargs)
        self.fields["vehicle"].queryset = Vehicle.objects.filter(status=Vehicle.Status.ACTIVE)
        if instance and instance.vehicle_id:
            self.fields["vehicle"].queryset = Vehicle.objects.filter(pk=instance.vehicle_id) | self.fields["vehicle"].queryset

    def clean(self):
        cleaned = super().clean()
        deliveries = cleaned.get("number_of_deliveries")
        returns = cleaned.get("number_of_returns")
        if deliveries is not None and returns is not None and returns > deliveries:
            self.add_error("number_of_returns", "Returns cannot exceed deliveries.")
        return cleaned
