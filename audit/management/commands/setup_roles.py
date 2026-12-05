from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand


ROLE_PERMISSIONS = {
    "Administrator": "all",
    "Data Entry Officer": set(),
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
                group.permissions.clear()
            self.stdout.write(self.style.SUCCESS(f"{'Created' if created else 'Updated'} {name}"))
