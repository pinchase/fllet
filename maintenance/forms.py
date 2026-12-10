from django import forms

from personnel.models import StaffMember
from .models import MaintenanceRecord


class MaintenanceRecordForm(forms.ModelForm):
    class Meta:
        model = MaintenanceRecord
        fields = ["vehicle", "service_type", "date_sent_to_garage", "date_returned", "previous_service_date", "mileage_before_repair", "mileage_after_repair", "actual_operator", "additional_operator", "amount_spent", "nature_of_repair", "garage_service_provider", "remarks"]
        widgets = {"date_sent_to_garage": forms.DateInput(attrs={"type": "date"}), "date_returned": forms.DateInput(attrs={"type": "date"}), "previous_service_date": forms.DateInput(attrs={"type": "date"}), "nature_of_repair": forms.Textarea(attrs={"rows": 3}), "remarks": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        instance = kwargs.get("instance")
        super().__init__(*args, **kwargs)
        active_staff = StaffMember.objects.filter(employment_status=StaffMember.EmploymentStatus.ACTIVE)
        for field_name in ("actual_operator", "additional_operator"):
            current_id = getattr(instance, f"{field_name}_id", None) if instance else None
            queryset = active_staff
            if current_id:
                queryset = StaffMember.objects.filter(pk=current_id) | queryset
            self.fields[field_name].queryset = queryset.distinct()

    def clean(self):
        cleaned = super().clean()
        primary = cleaned.get("actual_operator")
        additional = cleaned.get("additional_operator")
        if primary and additional and primary.pk == additional.pk:
            self.add_error("additional_operator", "Driver 2 cannot be the same as Driver 1.")
        return cleaned
