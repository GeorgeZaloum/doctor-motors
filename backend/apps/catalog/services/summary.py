"""Stock figures for the dashboards."""
from datetime import timedelta

from django.conf import settings
from django.db.models import Count, Sum
from django.utils import timezone

from shared.money import ZERO

from ..models import Vehicle


def stock(*, branch_id: int | None = None) -> dict:
    rows = Vehicle.objects.all() if branch_id is None else Vehicle.objects.filter(branch_id=branch_id)
    sale = rows.filter(usage="sale")
    on_sale = sale.filter(status="available")
    aging = on_sale.filter(listed_at__lte=timezone.now() - timedelta(days=settings.STOCK_AGING_DAYS)).count()
    return {
        "for_sale": on_sale.count(), "reserved": sale.filter(status="reserved").count(),
        "drafts": sale.filter(status="draft").count(), "aging": aging,
        "stock_value": on_sale.aggregate(total=Sum("list_price"))["total"] or ZERO,
        "rental_fleet": rows.filter(usage="rental").exclude(status__in=["retired", "draft"]).count(),
        "rented_now": rows.filter(usage="rental", status="rented").count(),
        "in_maintenance": rows.filter(status="maintenance").count(),
        "by_status": {r["status"]: r["n"] for r in rows.values("status").annotate(n=Count("id"))},
    }
