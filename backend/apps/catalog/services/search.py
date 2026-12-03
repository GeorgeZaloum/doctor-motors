"""The public showroom: listed cars for sale, with filters, sorting and a detail page."""
from django.db.models import Max, Min, OuterRef, Q, QuerySet, Subquery

from shared.exceptions import NotFound

from ..models import DoctorCheckReport, InspectionStatus, Make, Vehicle

PUBLIC_STATUSES = ("available", "reserved")
SORTS = {
    "newest": ("-listed_at", "-id"), "price_asc": ("list_price", "id"), "price_desc": ("-list_price", "id"),
    "year_desc": ("-year", "id"), "mileage_asc": ("mileage_km", "id"), "score_desc": ("-doctor_score", "id"),
}
RANGE_FILTERS = {
    "price_min": "list_price__gte", "price_max": "list_price__lte", "year_min": "year__gte", "year_max": "year__lte",
    "mileage_max": "mileage_km__lte", "horsepower_min": "horsepower__gte", "seats_min": "seats__gte",
}
CHOICE_FILTERS = ("body_type", "fuel_type", "transmission", "drivetrain", "condition", "regional_spec", "branch_id",
                  "make_id", "model_id")


def _with_score(rows: QuerySet[Vehicle]) -> QuerySet[Vehicle]:
    latest = (DoctorCheckReport.objects.filter(vehicle=OuterRef("pk"), status=InspectionStatus.COMPLETED)
              .order_by("-completed_at"))
    return rows.annotate(doctor_score=Subquery(latest.values("score")[:1]),
                         doctor_grade=Subquery(latest.values("grade")[:1]))


def showroom(*, search: str | None = None, sort: str = "newest", features: list[str] | None = None,
             score_min: int | None = None, color: str | None = None, **filters) -> QuerySet[Vehicle]:
    rows = _with_score(Vehicle.objects.filter(usage="sale", status__in=PUBLIC_STATUSES)
                       .select_related("make", "model").prefetch_related("photos"))
    for name, lookup in RANGE_FILTERS.items():
        if filters.get(name) is not None:
            rows = rows.filter(**{lookup: filters[name]})
    for name in CHOICE_FILTERS:
        if filters.get(name):
            rows = rows.filter(**{name: filters[name]})
    if color:
        rows = rows.filter(exterior_color__icontains=color)
    if score_min is not None:
        rows = rows.filter(doctor_score__gte=score_min)
    for code in features or []:
        rows = rows.filter(features__code=code)
    if search:
        term = search.strip()
        rows = rows.filter(Q(make__name_en__icontains=term) | Q(make__name_ar__icontains=term)
                           | Q(model__name_en__icontains=term) | Q(model__name_ar__icontains=term)
                           | Q(trim__icontains=term))
    return rows.distinct().order_by(*SORTS.get(sort, SORTS["newest"]))


def public_vehicle(*, vehicle_id: int) -> Vehicle:
    vehicle = (_with_score(Vehicle.objects.filter(pk=vehicle_id, usage="sale", status__in=PUBLIC_STATUSES))
               .select_related("make", "model").prefetch_related("photos", "features").first())
    if vehicle is None:
        raise NotFound("Vehicle not found.")
    return vehicle


def facets() -> dict:
    """Counts and ranges for the filter panel, over what is on sale right now."""
    rows = Vehicle.objects.filter(usage="sale", status__in=PUBLIC_STATUSES)
    bounds = rows.aggregate(price_min=Min("list_price"), price_max=Max("list_price"), year_min=Min("year"),
                            year_max=Max("year"), mileage_max=Max("mileage_km"))
    makes = (Make.objects.filter(vehicles__in=rows).distinct().order_by("name_en")
             .values("id", "slug", "name_ar", "name_en"))
    return {**bounds, "makes": list(makes)}


def public_cards(*, vehicle_ids) -> list[Vehicle]:
    """The listed ones among these cars, as the showroom shows them (others are silently left out)."""
    return list(_with_score(Vehicle.objects.filter(pk__in=set(vehicle_ids), usage="sale", status__in=PUBLIC_STATUSES))
                .select_related("make", "model").prefetch_related("photos"))
