"""Buying figures for the dashboards."""
from datetime import date

from django.db.models import Avg, Count

from ..models import OfferStatus, PurchaseOffer, RequestStatus, SellRequest


def acquisitions(*, since: date, until: date, branch_id: int | None = None) -> dict:
    rows = SellRequest.objects.filter(created_at__date__gte=since, created_at__date__lte=until)
    if branch_id is not None:
        rows = rows.filter(branch_id=branch_id)
    offers = PurchaseOffer.objects.filter(request__in=rows)
    accepted = offers.filter(status=OfferStatus.ACCEPTED)
    return {
        "requests": rows.count(), "by_purpose": {r["purpose"]: r["n"] for r in rows.values("purpose").annotate(n=Count("id"))},
        "offers": offers.count(), "accepted": accepted.count(),
        "bought": rows.filter(status__in=[RequestStatus.PURCHASED, RequestStatus.CREDITED]).count(),
        "average_price": accepted.aggregate(a=Avg("amount"))["a"],
    }
