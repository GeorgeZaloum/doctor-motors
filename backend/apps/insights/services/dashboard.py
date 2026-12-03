"""The dashboards: each role sees the figures of its own work, for its own branch when it is tied to one.

Insights owns no data: it asks each module for its summary through its public API and puts them side by side.
"""
from datetime import date, timedelta
from decimal import Decimal

from django.utils import timezone

from apps.acquisitions.public import acquisition_summary
from apps.billing.public import revenue_summary
from apps.catalog.public import stock_summary
from apps.rentals.public import rental_summary
from apps.sales.public import sales_summary
from shared.context import RequestContext
from shared.exceptions import AccessDenied, RuleViolation
from shared.roles import Role

PANELS = {
    Role.SYSTEM_ADMIN: ("sales", "rentals", "money", "stock", "buying"),
    Role.SALES_MANAGER: ("sales", "stock", "buying"),
    Role.RENTAL_MANAGER: ("rentals", "stock"),
    Role.ACCOUNTANT: ("money",),
}
MAX_DAYS = 366


def period(since: date | None, until: date | None) -> tuple[date, date]:
    until = until or timezone.localdate()
    since = since or until - timedelta(days=29)
    if since > until or (until - since).days > MAX_DAYS:
        raise RuleViolation(f"Choose a period of at most {MAX_DAYS} days, starting before it ends.")
    return since, until


def build(*, actor: RequestContext, since: date | None = None, until: date | None = None,
          branch_id: int | None = None) -> dict:
    panels = PANELS.get(actor.role)
    if panels is None:
        raise AccessDenied("Dashboards are for managers and accountants.")
    since, until = period(since, until)
    branch = actor.branch_id if actor.branch_id is not None else branch_id
    window = {"since": since, "until": until, "branch_id": branch}
    makers = {
        "sales": lambda: sales_summary(**window),
        "rentals": lambda: rental_summary(**window),
        "money": lambda: revenue_summary(**window),
        "stock": lambda: stock_summary(branch_id=branch),
        "buying": lambda: acquisition_summary(**window),
    }
    return _plain({"since": since, "until": until, "branch_id": branch, **{name: makers[name]() for name in panels}})


def _plain(value):
    """Money as strings with two decimals, like everywhere else in the API."""
    if isinstance(value, Decimal):
        return f"{value:.2f}"
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(item) for item in value]
    return value
