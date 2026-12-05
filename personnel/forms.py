from django import forms

from .models import StaffMember


class StaffMemberForm(forms.ModelForm):
    class Meta:
        model = StaffMember
        fields = ["full_name", "staff_identifier", "contact_information", "operational_role", "employment_status", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}
