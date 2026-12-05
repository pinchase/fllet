from django import forms

from .models import MaintenanceRecord


class MaintenanceRecordForm(forms.ModelForm):
    class Meta:
        model = MaintenanceRecord
        fields = ["vehicle", "date_sent_to_garage", "date_returned", "mileage_before_repair", "mileage_after_repair", "amount_spent", "nature_of_repair", "garage_service_provider", "remarks"]
        widgets = {"date_sent_to_garage": forms.DateInput(attrs={"type": "date"}), "date_returned": forms.DateInput(attrs={"type": "date"}), "nature_of_repair": forms.Textarea(attrs={"rows": 3}), "remarks": forms.Textarea(attrs={"rows": 2})}
