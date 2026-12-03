"""Generic, request-only permission checks (they read the token's role claim). Business rules belong
in services; which role may do what is decided by each module's rest/permissions.py."""
from collections.abc import Iterable

from rest_framework.permissions import SAFE_METHODS, BasePermission

from .context import get_context


def _signed_in(request) -> bool:
    return bool(request.user and request.user.is_authenticated)


class RolePermission(BasePermission):
    allowed_roles: frozenset[str] = frozenset()

    def has_permission(self, request, view) -> bool:
        return _signed_in(request) and get_context(request).role in self.allowed_roles


def roles(*allowed: str) -> type[RolePermission]:
    names = frozenset(str(role) for role in allowed)
    return type("HasRole_" + "_".join(sorted(names)), (RolePermission,), {"allowed_roles": names})


class ReadWritePermission(BasePermission):
    read_roles: frozenset[str] = frozenset()
    write_roles: frozenset[str] = frozenset()

    def has_permission(self, request, view) -> bool:
        if not _signed_in(request):
            return False
        allowed = self.read_roles if request.method in SAFE_METHODS else self.write_roles
        return get_context(request).role in allowed


def read_write(*, read: Iterable[str], write: Iterable[str]) -> type[ReadWritePermission]:
    attrs = {"read_roles": frozenset(map(str, read)), "write_roles": frozenset(map(str, write))}
    return type("ReadWrite", (ReadWritePermission,), attrs)
