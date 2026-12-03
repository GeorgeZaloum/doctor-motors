"""Bulk import from a file: makes & models (a manufacturer's range), and stock (cars).

The file may be Excel, CSV or XML (shared.tabular). Nothing that is already in the catalog is touched: a make or a
model matches by its English or Arabic name (or its slug), a car by its VIN. A preview runs the very same import
inside a transaction that is then rolled back, so it reports exactly what the real run would do. Imported cars start
as drafts, to be inspected, photographed and priced like any other.
"""
import io
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils.text import slugify

from apps.branches.public import get_branch_ids_by_codes
from shared.context import RequestContext
from shared.exceptions import AccessDenied, DomainError, NotFound, RuleViolation
from shared.roles import Role
from shared.tabular import read_table

from .. import vocabulary as v
from ..models import CarModel, Make, Vehicle
from . import reference, vehicles

KINDS = ("models", "vehicles")
CATALOG_EDITORS = {Role.SYSTEM_ADMIN, Role.SALES_MANAGER, Role.RENTAL_MANAGER}
MAX_LISTED = 300  # rows listed per group in a report (counts are always complete)

MODEL_COLUMNS = ["make_name_en", "make_name_ar", "make_country", "model_name_en", "model_name_ar", "body_type"]
VEHICLE_COLUMNS = ["vin", "make", "model", "year", "usage", "branch", "trim", "body_type", "fuel_type", "transmission",
                   "drivetrain", "exterior_color", "mileage_km", "list_price", "floor_price", "cost_price",
                   "engine_capacity_cc", "cylinders", "horsepower", "torque_nm", "gears", "doors", "seats", "battery_kwh",
                   "electric_range_km", "fuel_consumption_l_100km", "energy_consumption_kwh_100km", "top_speed_kmh",
                   "acceleration_0_100_s", "condition", "regional_spec", "interior_color", "previous_owners",
                   "plate_number", "description_ar", "description_en"]
INTEGERS = {"year", "mileage_km", "engine_capacity_cc", "cylinders", "horsepower", "torque_nm", "gears", "doors", "seats",
            "electric_range_km", "top_speed_kmh", "previous_owners"}
DECIMALS = {"list_price", "floor_price", "cost_price", "battery_kwh", "fuel_consumption_l_100km",
            "energy_consumption_kwh_100km", "acceleration_0_100_s"}
CHOICES = {"body_type": v.BODY_TYPES, "fuel_type": v.FUEL_TYPES, "transmission": v.TRANSMISSIONS,
           "drivetrain": v.DRIVETRAINS, "condition": v.CONDITIONS, "regional_spec": v.REGIONAL_SPECS,
           "usage": v.USAGES}
ALIASES = {"brand": "make", "make_name_en": "make", "make_en": "make", "model_name_en": "model", "model_en": "model",
           "branch_code": "branch", "price": "list_price", "mileage": "mileage_km", "colour": "exterior_color",
           "color": "exterior_color", "gearbox": "transmission", "fuel": "fuel_type", "body": "body_type"}


@dataclass
class ImportReport:
    kind: str
    rows: int = 0
    committed: bool = False
    created: list[dict] = field(default_factory=list)  # {row, label}
    existing: list[dict] = field(default_factory=list)
    errors: list[dict] = field(default_factory=list)  # {row, message}
    created_count: int = 0
    existing_count: int = 0
    error_count: int = 0

    def add(self, group: str, row: int, text: str) -> None:
        counter = {"created": "created_count", "existing": "existing_count", "errors": "error_count"}[group]
        setattr(self, counter, getattr(self, counter) + 1)
        items = getattr(self, group)
        if len(items) < MAX_LISTED:
            items.append({"row": row, "label" if group != "errors" else "message": text})


class _Rollback(Exception):
    """Ends a preview: everything the run wrote is undone."""


def run_import(*, actor: RequestContext, kind: str, upload, commit: bool) -> ImportReport:
    if kind not in KINDS:
        raise RuleViolation("Choose what the file holds: makes & models, or cars.", details={"field": "kind"})
    if kind == "models" and actor.role not in CATALOG_EDITORS:
        raise AccessDenied("Only managers can change the makes and models.")
    rows = read_table(upload, row_tags=("row", "make", "model", "vehicle", "car"), max_rows=5000 if kind == "models" else 2000)
    report = ImportReport(kind=kind, rows=len(rows))
    try:
        with transaction.atomic():
            (_import_models if kind == "models" else _import_vehicles)(actor, rows, report)
            if not commit:
                raise _Rollback
    except _Rollback:
        pass
    report.committed = commit
    return report


# ---- makes & models ---------------------------------------------------------------------------------------------
def _model_fields(row: dict[str, str]) -> tuple[str, str, str, str, str, str]:
    """(make_en, make_ar, country, model_en, model_ar, body). In nested XML a <model> row carries its own names as
    name_en / name_ar and its make's as make_name_en; a <make> row carries the make's names as name_en / name_ar."""
    nested_model = "make_name_en" in row and "name_en" in row
    make_en = row.get("make_name_en") or row.get("make") or row.get("brand") or ("" if nested_model else row.get("name_en", ""))
    make_ar = row.get("make_name_ar") or ("" if nested_model else row.get("name_ar", "")) or make_en
    model_en = row.get("model_name_en") or row.get("model") or (row.get("name_en", "") if nested_model else "")
    model_ar = row.get("model_name_ar") or (row.get("name_ar", "") if nested_model else "") or model_en
    country = row.get("make_country") or row.get("country", "")
    return make_en, make_ar, country, model_en, model_ar, row.get("body_type", "")


def _find_make(cache: dict[str, Make], make_en: str, make_ar: str) -> Make | None:
    for key in (slugify(make_en), make_en.lower(), make_ar.lower()):
        if key and key in cache:
            return cache[key]
    return None


def _remember_make(cache: dict[str, Make], make: Make) -> None:
    for key in (make.slug, make.name_en.lower(), make.name_ar.lower()):
        cache[key] = make


def _import_models(actor: RequestContext, rows: list[dict[str, str]], report: ImportReport) -> None:
    makes: dict[str, Make] = {}
    for make in Make.objects.all():
        _remember_make(makes, make)
    models: dict[tuple[int, str], CarModel] = {}
    for model in CarModel.objects.all():
        for key in (model.slug, model.name_en.lower(), model.name_ar.lower()):
            models[(model.make_id, key)] = model
    for number, row in enumerate(rows, start=2):
        make_en, make_ar, country, model_en, model_ar, body = _model_fields(row)
        if not make_en:
            report.add("errors", number, "The make's English name is missing.")
            continue
        if body:
            body = _choice("body_type", body)
            if body is None:
                report.add("errors", number, f"Unknown body type: {row.get('body_type')}.")
                continue
        make = _find_make(makes, make_en, make_ar)
        if make is None:
            if not slugify(make_en):
                report.add("errors", number, "The make's English name needs latin letters.")
                continue
            make = reference.add_make(slug=slugify(make_en)[:60], name_ar=make_ar[:100], name_en=make_en[:100],
                                      country=country[:60])
            _remember_make(makes, make)
            report.add("created", number, make_en)
        elif not model_en:
            report.add("existing", number, make_en)
        if not model_en:
            continue
        found = next((models[(make.id, key)] for key in (slugify(model_en), model_en.lower(), model_ar.lower())
                      if (make.id, key) in models), None)
        label = f"{make.name_en} {model_en}"
        if found is not None:
            report.add("existing", number, label)
            continue
        if not slugify(model_en):
            report.add("errors", number, "The model's English name needs latin letters.")
            continue
        model = reference.add_model(make_id=make.id, slug=slugify(model_en)[:80], name_ar=model_ar[:100],
                                    name_en=model_en[:100], body_type=body or "")
        for key in (model.slug, model.name_en.lower(), model.name_ar.lower()):
            models[(make.id, key)] = model
        report.add("created", number, label)


# ---- cars -------------------------------------------------------------------------------------------------------
def _choice(name: str, text: str) -> str | None:
    """A vocabulary value from its code or its English / Arabic label, case-insensitive."""
    wanted = text.strip().lower()
    for value, english, arabic in CHOICES[name]:
        if wanted in (value.lower(), english.lower(), arabic.lower()):
            return value
    return None


def _vehicle_fields(row: dict[str, str]) -> dict:
    """Typed fields from a row's text, or RuleViolation naming the first bad column."""
    fields: dict = {}
    for key, text in row.items():
        key = ALIASES.get(key, key)
        if not text or key not in VEHICLE_COLUMNS:
            continue
        if key in INTEGERS:
            try:
                fields[key] = int(Decimal(text.replace(",", "")))
            except (InvalidOperation, ValueError):
                raise RuleViolation(f"{key} must be a whole number.") from None
        elif key in DECIMALS:
            try:
                fields[key] = Decimal(text.replace(",", ""))
            except InvalidOperation:
                raise RuleViolation(f"{key} must be a number.") from None
        elif key in CHOICES:
            value = _choice(key, text)
            if value is None:
                raise RuleViolation(f"Unknown {key}: {text}.")
            fields[key] = value
        else:
            fields[key] = text
    return fields


def _import_vehicles(actor: RequestContext, rows: list[dict[str, str]], report: ImportReport) -> None:
    branch_ids = get_branch_ids_by_codes(codes=[row.get("branch") or row.get("branch_code", "") for row in rows])
    known_vins = set(Vehicle.objects.filter(vin__in={row.get("vin", "").strip().upper() for row in rows})
                     .values_list("vin", flat=True))
    makes: dict[str, Make] = {}
    for make in Make.objects.all():
        _remember_make(makes, make)
    models: dict[tuple[int, str], CarModel] = {}
    for model in CarModel.objects.all():
        for key in (model.slug, model.name_en.lower(), model.name_ar.lower()):
            models[(model.make_id, key)] = model
    for number, row in enumerate(rows, start=2):
        vin = row.get("vin", "").strip().upper()
        try:
            fields = _vehicle_fields(row)
            if not vin:
                raise RuleViolation("The VIN is missing.")
            if vin in known_vins:
                report.add("existing", number, vin)
                continue
            make = _find_make(makes, fields.pop("make", ""), "")
            if make is None:
                raise RuleViolation("Unknown make: import the makes and models first.")
            model_name = str(fields.pop("model", "")).lower()
            model = next((models[(make.id, key)] for key in (slugify(model_name), model_name)
                          if key and (make.id, key) in models), None)
            if model is None:
                raise RuleViolation(f"Unknown {make.name_en} model: import the models first.")
            branch_id = branch_ids.get(str(fields.pop("branch", "")).lower())
            if branch_id is None:
                raise RuleViolation("Unknown branch code.")
            fields.pop("vin", None)
            fields.setdefault("condition", "used")
            fields.setdefault("source", "dealer_import")
            fields.setdefault("acquired_on", date.today())
            usage = fields.pop("usage", "sale")
            with transaction.atomic():  # a bad row never spoils the others
                vehicles.create(actor=actor, usage=usage, branch_id=branch_id, make_id=make.id, model_id=model.id,
                                vin=vin, **fields)
            known_vins.add(vin)
            report.add("created", number, f"{vin} · {make.name_en} {model.name_en} {fields.get('year', '')}".strip())
        except DomainError as error:  # a rule the car breaks: reported for its row, the others go on
            report.add("errors", number, f"{vin or '—'}: {error}")


# ---- templates --------------------------------------------------------------------------------------------------
SAMPLES = {
    "models": [["Toyota", "تويوتا", "Japan", "Corolla", "كورولا", "sedan"],
               ["Toyota", "تويوتا", "Japan", "RAV4", "راف فور", "suv"]],
    "vehicles": [["JTDBR32E720123456", "Toyota", "Corolla", "2022", "sale", "damascus", "1.6 XLi", "sedan", "petrol",
                  "cvt", "fwd", "White", "35000", "19500", "18500", "16800", "1598", "4", "122", "153", "", "4", "5",
                  "", "", "6.3", "", "185", "10.9", "used", "gcc", "Black", "1", "", "", ""]],
}


def template(*, kind: str, fmt: str) -> tuple[bytes, str, str]:
    """A ready-to-fill file: (content, content type, file name)."""
    if kind not in KINDS or fmt not in ("xlsx", "csv", "xml"):
        raise NotFound("No such template.")
    columns = MODEL_COLUMNS if kind == "models" else VEHICLE_COLUMNS
    rows = SAMPLES[kind]
    name = f"doctor-motors-{kind}"
    if fmt == "csv":
        import csv

        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(columns)
        writer.writerows(rows)
        return buffer.getvalue().encode("utf-8-sig"), "text/csv; charset=utf-8", f"{name}.csv"
    if fmt == "xml":
        from xml.sax.saxutils import quoteattr

        if kind == "models":
            body = ('<catalog>\n  <make name_en="Toyota" name_ar="تويوتا" country="Japan">\n'
                    '    <model name_en="Corolla" name_ar="كورولا" body_type="sedan"/>\n'
                    '    <model name_en="RAV4" name_ar="راف فور" body_type="suv"/>\n  </make>\n</catalog>\n')
        else:
            attributes = " ".join(f"{key}={quoteattr(value)}" for key, value in zip(columns, rows[0], strict=True) if value)
            body = f"<vehicles>\n  <vehicle {attributes}/>\n</vehicles>\n"
        return ('<?xml version="1.0" encoding="UTF-8"?>\n' + body).encode("utf-8"), "application/xml", f"{name}.xml"
    from openpyxl import Workbook
    from openpyxl.styles import Font

    book = Workbook()
    sheet = book.active
    sheet.title = kind
    sheet.append(columns)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for row in rows:
        sheet.append(row)
    for index, column in enumerate(columns, start=1):
        sheet.column_dimensions[sheet.cell(row=1, column=index).column_letter].width = max(12, len(column) + 2)
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", f"{name}.xlsx"
