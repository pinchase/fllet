from hashlib import sha256

from .models import OperationalAlert


def make_fingerprint(kind, identifier):
    return sha256(f"{kind}:{identifier}".encode("utf-8")).hexdigest()


def upsert_alert(*, kind, identifier, severity, title, message, vehicle=None, staff_member=None, metadata=None):
    fingerprint = make_fingerprint(kind, identifier)
    alert, _ = OperationalAlert.objects.update_or_create(
        fingerprint=fingerprint,
        defaults={
            "kind": kind,
            "severity": severity,
            "title": title,
            "message": message,
            "vehicle": vehicle,
            "staff_member": staff_member,
            "metadata": metadata or {},
            "resolved": False,
        },
    )
    return alert


def resolve_alerts_not_in(*, kind, fingerprints):
    OperationalAlert.objects.filter(kind=kind, resolved=False).exclude(fingerprint__in=fingerprints).update(resolved=True)
