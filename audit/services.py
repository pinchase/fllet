from django.forms.models import model_to_dict

from .models import AuditLog


def snapshot(instance):
    values = model_to_dict(instance)
    return {key: str(value) if value is not None else None for key, value in values.items()}


def record_change(*, user, action, instance, previous=None, reason=""):
    AuditLog.objects.create(
        action=action,
        model_name=instance.__class__.__name__,
        object_id=str(instance.pk),
        user=user if getattr(user, "is_authenticated", False) else None,
        reason=reason,
        previous_values=previous or {},
        new_values=snapshot(instance),
    )
