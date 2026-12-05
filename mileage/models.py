from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from personnel.models import StaffMember
from vehicles.models import Vehicle


class MileageRecord(models.Model):
    class Session(models.TextChoices):
        MORNING = "morning", "Morning"
        EVENING = "evening", "Evening"

    class ReadingStatus(models.TextChoices):
        RECORDED = "recorded", "Recorded"
        UNAVAILABLE = "unavailable", "Odometer unavailable"
        NOT_APPLICABLE = "not_applicable", "Not applicable"
        PENDING = "pending", "Pending verification"

    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="mileage_records")
    recording_date = models.DateField()
    session = models.CharField(max_length=8, choices=Session.choices)
    odometer_reading = models.PositiveBigIntegerField(null=True, blank=True, validators=[MinValueValidator(0)])
    reading_status = models.CharField(max_length=20, choices=ReadingStatus.choices, default=ReadingStatus.RECORDED)
    movement_time = models.TimeField(null=True, blank=True)
    actual_operator = models.ForeignKey(StaffMember, null=True, blank=True, on_delete=models.PROTECT, related_name="mileage_records")
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="mileage_submissions")
    remarks = models.TextField(blank=True)
    correction_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-recording_date", "vehicle__registration_number", "session"]
        constraints = [models.UniqueConstraint(fields=["vehicle", "recording_date", "session"], name="unique_vehicle_date_mileage_session")]
        indexes = [models.Index(fields=["recording_date", "vehicle"]), models.Index(fields=["reading_status"])]

    def clean(self):
        if self.reading_status == self.ReadingStatus.RECORDED and self.odometer_reading is None:
            raise ValidationError({"odometer_reading": "A recorded reading requires an odometer value."})
        if self.reading_status != self.ReadingStatus.RECORDED and self.odometer_reading is not None:
            raise ValidationError({"odometer_reading": "Do not enter an odometer value for an unavailable or pending reading."})

    def __str__(self):
        return f"{self.vehicle} {self.recording_date} {self.get_session_display()}"

    @classmethod
    def daily_distance(cls, vehicle, recording_date):
        records = cls.objects.filter(vehicle=vehicle, recording_date=recording_date)
        morning = records.filter(session=cls.Session.MORNING, reading_status=cls.ReadingStatus.RECORDED).first()
        evening = records.filter(session=cls.Session.EVENING, reading_status=cls.ReadingStatus.RECORDED).first()
        if not morning or not evening or morning.odometer_reading is None or evening.odometer_reading is None:
            return None
        return evening.odometer_reading - morning.odometer_reading
