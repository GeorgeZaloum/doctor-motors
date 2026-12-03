"""The Doctor Check: inspecting a car item by item, scoring it, and publishing a verifiable report."""
import secrets

from django.db import IntegrityError, transaction
from django.db.models import QuerySet
from django.utils import timezone

from shared.context import RequestContext
from shared.exceptions import Conflict, NotFound, RuleViolation
from shared.uploads import clean_image

from .. import checklist
from ..models import CheckItemResult, DoctorCheckReport, InspectionStatus
from ..vocabulary import VehicleStatus as S
from . import access
from .vehicles import locked_vehicle

VERIFY_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _verify_code() -> str:
    return "".join(secrets.choice(VERIFY_ALPHABET) for _ in range(12))


@transaction.atomic
def start(*, actor: RequestContext, vehicle_id: int, odometer_km: int) -> DoctorCheckReport:
    vehicle = locked_vehicle(vehicle_id)
    access.ensure_can_inspect(actor, vehicle)
    if vehicle.status in (S.SOLD, S.RETIRED, S.IN_TRANSIT, S.RENTED):
        raise RuleViolation(f"A car that is {vehicle.status} cannot be inspected now.")
    try:
        with transaction.atomic():
            return DoctorCheckReport.objects.create(vehicle=vehicle, inspector_user_id=actor.user_id,
                                                    odometer_km=odometer_km, verify_code=_verify_code())
    except IntegrityError as exc:
        raise Conflict("This car already has an inspection in progress.") from exc


def _open_report(actor: RequestContext, report_id: int) -> DoctorCheckReport:
    report = (DoctorCheckReport.objects.select_for_update().select_related("vehicle")
              .filter(pk=report_id, status=InspectionStatus.IN_PROGRESS).first())
    if report is None:
        raise NotFound("Open inspection not found.")
    access.ensure_can_inspect(actor, report.vehicle)
    if report.inspector_user_id != actor.user_id and actor.branch_id is not None:
        raise NotFound("Open inspection not found.")
    return report


@transaction.atomic
def record(*, actor: RequestContext, report_id: int, items: list[dict]) -> DoctorCheckReport:
    report = _open_report(actor, report_id)
    unknown = [item["code"] for item in items if item["code"] not in checklist.ITEMS]
    if unknown:
        raise RuleViolation("Unknown checklist items.", details={"codes": unknown})
    wanted = {item["code"]: (item["result"], item.get("note", "")) for item in items}  # a repeated code: last wins
    existing = {row.code: row for row in CheckItemResult.objects.filter(report=report, code__in=wanted)}
    now = timezone.now()
    changed, added = [], []
    for code, (result, note) in wanted.items():
        row = existing.get(code)
        if row is None:
            added.append(CheckItemResult(report=report, code=code, result=result, note=note))
        else:
            row.result, row.note, row.updated_at = result, note, now
            changed.append(row)
    CheckItemResult.objects.bulk_update(changed, ["result", "note", "updated_at"])
    CheckItemResult.objects.bulk_create(added)  # the report row is locked, so no one else adds the same codes
    return report


@transaction.atomic
def add_item_photo(*, actor: RequestContext, report_id: int, code: str, upload) -> CheckItemResult:
    report = _open_report(actor, report_id)
    item = CheckItemResult.objects.filter(report=report, code=code).first()
    if item is None:
        raise NotFound("Record a result for this item first.")
    if item.photo:
        item.photo.delete(save=False)
    item.photo = clean_image(upload)
    item.save(update_fields=["photo", "updated_at"])
    return item


@transaction.atomic
def complete(*, actor: RequestContext, report_id: int, summary_ar: str = "", summary_en: str = "") -> DoctorCheckReport:
    report = _open_report(actor, report_id)
    results = dict(report.items.values_list("code", "result"))
    missing = [code for code in checklist.ITEMS if code not in results]
    if missing:
        raise RuleViolation("Answer every checklist item (n/a where it does not apply).",
                            details={"missing": missing[:20], "missing_count": len(missing)})
    outcome = checklist.evaluate(results)
    report.status, report.completed_at = InspectionStatus.COMPLETED, timezone.now()
    report.score, report.grade, report.certified = outcome.score, outcome.grade, outcome.certified
    report.critical_failures = list(outcome.critical_failures)
    report.summary_ar, report.summary_en = summary_ar, summary_en
    report.save()
    vehicle = report.vehicle
    vehicle.mileage_km = max(vehicle.mileage_km, report.odometer_km)
    if vehicle.condition != "new":
        vehicle.condition = "certified" if outcome.certified else "used"
    vehicle.save(update_fields=["mileage_km", "condition", "updated_at"])
    return report


def for_vehicle(*, vehicle_id: int) -> QuerySet[DoctorCheckReport]:
    return DoctorCheckReport.objects.filter(vehicle_id=vehicle_id).prefetch_related("items")


def get(*, report_id: int) -> DoctorCheckReport:
    report = DoctorCheckReport.objects.prefetch_related("items").select_related("vehicle").filter(pk=report_id).first()
    if report is None:
        raise NotFound("Inspection not found.")
    return report


def latest_completed(*, vehicle_id: int) -> DoctorCheckReport | None:
    return (DoctorCheckReport.objects.filter(vehicle_id=vehicle_id, status=InspectionStatus.COMPLETED)
            .prefetch_related("items").order_by("-completed_at").first())


def verify(*, code: str) -> DoctorCheckReport:
    """Public check of a printed report's QR / code: genuine and completed, or 404."""
    report = (DoctorCheckReport.objects.select_related("vehicle__make", "vehicle__model").prefetch_related("items")
              .filter(verify_code=(code or "").strip().upper(), status=InspectionStatus.COMPLETED).first())
    if report is None:
        raise NotFound("No completed Doctor Check has this code.")
    return report
