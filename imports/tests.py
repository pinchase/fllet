from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from .forms import ImportUploadForm
from .models import ImportBatch
from .services import validate_and_import
from vehicles.models import Vehicle


TEMPLATE_PATH = Path(__file__).resolve().parent.parent / "docs" / "vans_dispatch_upload_template.xlsx"


class ImportTests(TestCase):
    def test_csv_import_rejects_duplicate_vehicle_without_partial_write(self):
        Vehicle.objects.create(registration_number="KGG 606G", vehicle_type="van", work_type="sales")
        content = b"registration_number,vehicle_type,work_type\nKGG 606G,van,sales\nKHH 707H,van,delivery\n"
        upload = SimpleUploadedFile("vehicles.csv", content, content_type="text/csv")
        total, imported, errors = validate_and_import(upload, "vehicles", None)
        self.assertEqual(total, 2)
        self.assertEqual(imported, 0)
        self.assertTrue(errors)
        self.assertFalse(Vehicle.objects.filter(registration_number="KHH 707H").exists())

    def test_vans_dispatch_form_requires_a_workbook(self):
        form = ImportUploadForm(
            data={"import_type": "vans_dispatch"},
            files={"uploaded_file": SimpleUploadedFile("dispatch.csv", b"a,b\n1,2\n", content_type="text/csv")},
        )
        self.assertFalse(form.is_valid())
        self.assertIn("XLSX or XLSM", str(form.errors))

    def test_vans_dispatch_template_imports_and_reupload_is_rejected(self):
        user = get_user_model().objects.create_user(username="importer")

        def upload():
            return SimpleUploadedFile("vans_dispatch_upload_template.xlsx", TEMPLATE_PATH.read_bytes(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

        total, imported, errors = validate_and_import(upload(), "vans_dispatch", user)
        self.assertEqual((total, imported, errors), (3, 3, []))
        self.assertEqual(Vehicle.objects.count(), 1)
        self.assertEqual(ImportBatch.objects.count(), 0)

        total, imported, errors = validate_and_import(upload(), "vans_dispatch", user)
        self.assertEqual(total, 3)
        self.assertEqual(imported, 0)
        self.assertTrue(errors)
