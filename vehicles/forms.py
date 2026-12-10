from django import forms

from personnel.models import StaffMember

from .models import ComplianceDocument, ServiceSchedule, Vehicle, VehicleAssignment


class VehicleForm(forms.ModelForm):
    class Meta:
        model = Vehicle
        fields = ["registration_number", "chassis_number", "vehicle_type", "work_type", "assigned_driver", "status", "tank_capacity_litres", "remarks"]
        widgets = {"remarks": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assigned_driver"].queryset = StaffMember.objects.filter(employment_status=StaffMember.EmploymentStatus.ACTIVE)


class VehicleAssignmentForm(forms.ModelForm):
    class Meta:
        model = VehicleAssignment
        fields = ["staff_member", "start_date", "end_date", "assignment_role", "notes"]
        widgets = {"start_date": forms.DateInput(attrs={"type": "date"}), "end_date": forms.DateInput(attrs={"type": "date"}), "notes": forms.Textarea(attrs={"rows": 2})}


class ServiceScheduleForm(forms.ModelForm):
    class Meta:
        model = ServiceSchedule
        fields = ["vehicle", "interval_kilometres", "interval_days", "last_service_date", "last_service_odometer", "notes"]
        widgets = {"last_service_date": forms.DateInput(attrs={"type": "date"}), "notes": forms.Textarea(attrs={"rows": 3})}


class ComplianceDocumentForm(forms.ModelForm):
    class Meta:
        model = ComplianceDocument
        fields = ["vehicle", "staff_member", "document_type", "document_number", "issue_date", "expiry_date", "file", "remarks"]
        widgets = {"issue_date": forms.DateInput(attrs={"type": "date"}), "expiry_date": forms.DateInput(attrs={"type": "date"}), "remarks": forms.Textarea(attrs={"rows": 3})}

    def clean(self):
        cleaned = super().clean()
        document_type = cleaned.get("document_type")
        if document_type == ComplianceDocument.DocumentType.DRIVERS_LICENCE:
            self.fields["vehicle"].required = False
        return cleaned
