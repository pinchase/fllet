from django import forms


class ImportUploadForm(forms.Form):
    import_type = forms.ChoiceField(choices=[("vehicles", "Vehicles"), ("personnel", "Personnel"), ("fuel", "Fuel transactions"), ("deliveries", "Delivery records")])
    uploaded_file = forms.FileField()

    def clean_uploaded_file(self):
        uploaded_file = self.cleaned_data["uploaded_file"]
        if not uploaded_file.name.lower().endswith((".csv", ".xlsx")):
            raise forms.ValidationError("Upload a CSV or XLSX file.")
        if uploaded_file.size > 10 * 1024 * 1024:
            raise forms.ValidationError("Files must be 10 MB or smaller.")
        return uploaded_file
