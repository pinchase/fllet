from functools import wraps

from django.core.exceptions import PermissionDenied


ADMIN_GROUPS = {"Administrator"}
ENTRY_GROUPS = {"Data Entry Officer"}
EDIT_GROUPS = ADMIN_GROUPS | ENTRY_GROUPS


def has_any_role(user, roles):
    return user.is_superuser or user.groups.filter(name__in=roles).exists()


def role_required(roles):
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(request, *args, **kwargs):
            if not has_any_role(request.user, roles):
                raise PermissionDenied
            return view_func(request, *args, **kwargs)

        return wrapped

    return decorator
