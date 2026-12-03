from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class VehicleDTO:
    """What another module needs to sell or rent a car. No cost price."""

    id: int
    stock_number: str
    usage: str
    status: str
    branch_id: int
    make_id: int
    model_id: int
    title_ar: str
    title_en: str
    year: int
    body_type: str
    fuel_type: str
    condition: str
    list_price: Decimal | None
    floor_price: Decimal | None
    vin_tail: str
    hold_key: str


@dataclass(frozen=True)
class ShowroomCardDTO:
    """A car as the public showroom shows it - only for cars that are listed right now."""

    id: int
    make_id: int
    model_id: int
    branch_id: int
    title_ar: str
    title_en: str
    make_ar: str
    make_en: str
    model_ar: str
    model_en: str
    trim: str
    year: int
    body_type: str
    fuel_type: str
    transmission: str
    condition: str
    mileage_km: int
    exterior_color: str
    status: str
    list_price: Decimal | None
    cover_photo: str | None  # media URL path
    doctor_score: int | None
    doctor_grade: str | None


@dataclass(frozen=True)
class RentalCardDTO:
    """What a renter sees of a fleet car before booking: the photos and the few specs that decide a rental."""

    id: int
    trim: str
    transmission: str
    seats: int
    doors: int
    exterior_color: str
    photos: tuple[str, ...]  # media URL paths, cover first
    fuel_consumption_l_100km: Decimal | None = None
    energy_consumption_kwh_100km: Decimal | None = None
    battery_kwh: Decimal | None = None
