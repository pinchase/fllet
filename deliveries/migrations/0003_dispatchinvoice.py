import django.core.validators
import django.db.models.deletion
from decimal import Decimal
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("deliveries", "0002_initial"),
        ("vehicles", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="DispatchInvoice",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("invoice_number", models.CharField(max_length=80, unique=True)),
                ("invoice_date", models.DateField()),
                ("invoice_time", models.TimeField()),
                ("invoice_value", models.DecimalField(decimal_places=2, max_digits=14, validators=[django.core.validators.MinValueValidator(Decimal("0.01"))])),
                ("customer", models.CharField(max_length=200)),
                ("region", models.CharField(max_length=120)),
                ("route", models.CharField(max_length=120)),
                ("location", models.CharField(blank=True, max_length=160)),
                ("status", models.CharField(choices=[("Pending", "Pending"), ("Delivered", "Delivered")], default="Pending", max_length=16)),
                ("delivery_date", models.DateField(blank=True, null=True)),
                ("delivery_time", models.TimeField(blank=True, null=True)),
                ("approved_by", models.CharField(max_length=160)),
                ("recorded_by_name", models.CharField(max_length=160)),
                ("updated_by_name", models.CharField(blank=True, max_length=160)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("vehicle", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="dispatch_invoices", to="vehicles.vehicle")),
            ],
            options={"ordering": ["-invoice_date", "invoice_number"]},
        ),
    ]
