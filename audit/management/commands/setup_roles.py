from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand


ROLE_PERMISSIONS = {
    "Administrator": "all",
    "Management": {"view"},
    "Operations Officer": {"view", "add", "change"},
    "Data Entry Officer": {"view", "add", "change"},
    "Viewer": {"view"},
}


class Command(BaseCommand):
    help = "Create or refresh the standard Fleet Operations role groups."

    def handle(self, *args, **options):
        permissions = Permission.objects.select_related("content_type")
        for name, actions in ROLE_PERMISSIONS.items():
            group, created = Group.objects.get_or_create(name=name)
            if actions == "all":
                group.permissions.set(permissions)
            else:
                group.permissions.set(permissions.filter(codename__regex=r"^(%s)_" % "|".join(actions)))
            self.stdout.write(self.style.SUCCESS(f"{'Created' if created else 'Updated'} {name}"))
