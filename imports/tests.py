from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from vehicles.models import Vehicle

from .services import validate_and_import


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
