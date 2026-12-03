"""Sales figures for the dashboards."""
from datetime import date

from django.db.models import Count, Sum

from shared.money import ZERO

from ..models import Deal, DealStatus, Lead, LeadStatus, TestDrive


def sales(*, since: date, until: date, branch_id: int | None = None) -> dict:
    def scoped(model):
        rows = model.objects.filter(created_at__date__gte=since, created_at__date__lte=until)
        return rows if branch_id is None else rows.filter(branch_id=branch_id)

    leads = scoped(Lead)
    won = leads.filter(status=LeadStatus.WON).count()
    paid = (Deal.objects.filter(status__in=[DealStatus.PAID, DealStatus.DELIVERED], paid_at__date__gte=since,
                                paid_at__date__lte=until))
    if branch_id is not None:
        paid = paid.filter(branch_id=branch_id)
    top = list(paid.values("agent_user_id").annotate(deals=Count("id"), amount=Sum("final_amount"))
               .order_by("-amount")[:5])
    return {
        "leads": leads.count(), "leads_by_status": {r["status"]: r["n"] for r in leads.values("status").annotate(n=Count("id"))},
        "lead_conversion_percent": round(100 * won / leads.count(), 1) if leads.count() else 0.0,
        "test_drives": scoped(TestDrive).count(),
        "deals_open": scoped(Deal).exclude(status__in=[DealStatus.PAID, DealStatus.DELIVERED, DealStatus.CANCELLED]).count(),
        "deals_paid": paid.count(), "sales_amount": paid.aggregate(t=Sum("final_amount"))["t"] or ZERO,
        "discounts_given": paid.aggregate(t=Sum("discount_total"))["t"] or ZERO,
        "top_agents": top,
    }
