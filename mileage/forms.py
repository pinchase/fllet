from django import forms

from vehicles.models import Vehicle

from .models import MileageRecord


class MileageRecordForm(forms.ModelForm):
    class Meta:
        model = MileageRecord
        fields = ["vehicle", "recording_date", "session", "odometer_reading", "reading_status", "movement_time", "actual_operator", "remarks", "correction_reason"]
        widgets = {"recording_date": forms.DateInput(attrs={"type": "date"}), "movement_time": forms.TimeInput(attrs={"type": "time"}), "remarks": forms.Textarea(attrs={"rows": 2}), "correction_reason": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        instance = kwargs.get("instance")
        super().__init__(*args, **kwargs)
        self.fields["vehicle"].queryset = Vehicle.objects.filter(status=Vehicle.Status.ACTIVE)
        if instance and instance.vehicle_id:
            self.fields["vehicle"].queryset = Vehicle.objects.filter(pk=instance.vehicle_id) | self.fields["vehicle"].queryset

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("reading_status") == MileageRecord.ReadingStatus.RECORDED and cleaned.get("odometer_reading") is None:
            self.add_error("odometer_reading", "Enter a reading or select an unavailable status.")
        return cleaned
