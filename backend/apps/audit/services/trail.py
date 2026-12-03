"""Recording and reading the staff audit trail."""
from datetime import datetime

from django.db.models import QuerySet

from ..models import AuditEntry

# Paths whose very URL is personal security data never enter the trail.
UNRECORDED_PREFIXES = ("/api/v1/auth/",)


def record(*, user_id: int, role: str, branch_id: int | None, method: str, path: str, status_code: int,
           ip_address: str | None) -> None:
    if path.startswith(UNRECORDED_PREFIXES):
        return
    AuditEntry.objects.create(
        user_id=user_id, role=role[:32], branch_id=branch_id, method=method[:8], path=path[:300],
        status_code=status_code, ip_address=(ip_address or "")[:64],
    )


def entries(*, user_id: int | None = None, branch_id: int | None = None, since: datetime | None = None,
            until: datetime | None = None) -> QuerySet[AuditEntry]:
    rows = AuditEntry.objects.all()
    if user_id is not None:
        rows = rows.filter(user_id=user_id)
    if branch_id is not None:
        rows = rows.filter(branch_id=branch_id)
    if since is not None:
        rows = rows.filter(at__gte=since)
    if until is not None:
        rows = rows.filter(at__lt=until)
    return rows
