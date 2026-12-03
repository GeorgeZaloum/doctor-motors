"""Demo data for local development:  python -m tools.demo.seed_demo

Refuses to run unless DJANGO_DEBUG is on. Everything is created through the real HTTP API (sign-up, invitation
links, Doctor Check, listing ...), exactly as people would, so the demo exercises the same rules as production.
Safe to run again: it stops when the demo admin already exists.
"""
import io
import os
import random
import re
import sys
from datetime import date, timedelta

DEMO_PASSWORD = "Demo-Motors-2026!"  # demo only - DEBUG builds
ADMIN_EMAIL = "admin@doctor-motors.demo"


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django

    django.setup()
    from django.conf import settings

    if not settings.DEBUG:
        raise SystemExit("seed_demo runs with DJANGO_DEBUG=true only.")
    Demo().run()


class Demo:
    def __init__(self) -> None:
        from django.core import mail
        from django.test.utils import override_settings
        from rest_framework.test import APIClient

        self.APIClient = APIClient
        self.mail = mail
        override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
                          ANON_THROTTLE_RATE="100000/min", AUTH_THROTTLE_RATE="100000/min",
                          AUTH_ACCOUNT_THROTTLE_RATE="100000/min", SIGNUP_THROTTLE_RATE="100000/min",
                          BILLING_PAYMENT_GATEWAY="apps.billing.services.ports.SandboxGateway").enable()
        mail.outbox = []

    # ---- HTTP helpers --------------------------------------------------------------------------------------
    def client(self, access: str | None = None):
        client = self.APIClient(HTTP_HOST="localhost")
        if access:
            client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        return client

    @staticmethod
    def ok(response) -> dict:
        if response.status_code not in (200, 201, 202, 204):
            raise SystemExit(f"demo seed failed: {response.status_code} {response.content[:400]!r}")
        return response.json()["data"] if response.content and response.status_code != 204 else {}

    def login(self, email: str):
        session = self.ok(self.client().post("/api/v1/auth/login/", {"email": email, "password": DEMO_PASSWORD},
                                             format="json"))
        return self.client(session["access"]), session["user"]["id"]

    def token_for(self, email: str) -> str:
        bodies = [m.body for m in self.mail.outbox if email in m.to and "token=" in m.body]
        return re.search(r"token=([\w-]+)", bodies[-1]).group(1)

    # ---- the demo ------------------------------------------------------------------------------------------
    def run(self) -> None:
        from django.core.management import call_command

        from django.contrib.auth import get_user_model

        if get_user_model().objects.filter(email=ADMIN_EMAIL).exists():
            print("Demo data already there. Accounts:")
            self.print_accounts()
            return
        call_command("seed_catalog", stdout=io.StringIO())
        call_command("create_system_admin", email=ADMIN_EMAIL, full_name="مدير النظام", password=DEMO_PASSWORD,
                     stdout=io.StringIO())
        self.admin, _ = self.login(ADMIN_EMAIL)
        self.branches = {code: self.branch(code, *names) for code, *names in BRANCHES}
        damascus = self.branches["damascus"]
        self.staff = {role: self.invite(role, branch) for role, branch in (
            ("sales_manager", None), ("rental_manager", None), ("accountant", None),
            ("sales_agent", damascus), ("rental_agent", damascus), ("inspector", damascus))}
        self.customers = [self.sign_up(email, name, lang) for email, name, lang in CUSTOMERS]
        self.verify_license(self.customers[0])
        sale_cars = [self.listed_car(spec, usage="sale", branch=self.branches[spec.pop("branch")]) for spec in SALE_CARS]
        rental_cars = [self.listed_car(spec, usage="rental", branch=damascus) for spec in RENTAL_CARS]
        self.rentals_setup(rental_cars)
        hybrid_month, rental_season = self.offers()
        self.showcase(sale_cars, hybrid_month, rental_season)
        print(f"Demo ready: {len(self.branches)} branches, {len(self.staff)} staff, {len(self.customers)} customers, "
              f"{len(sale_cars)} cars for sale, {len(rental_cars)} rental cars.")
        self.print_accounts()

    def branch(self, code: str, name_ar: str, name_en: str, city_ar: str, city_en: str, sales: bool) -> int:
        branch = self.ok(self.admin.post("/api/v1/branches/manage/", {
            "code": code, "name_ar": name_ar, "name_en": name_en, "city_ar": city_ar, "city_en": city_en,
            "address_ar": f"{city_ar} - الشارع الرئيسي", "address_en": f"{city_en} - Main road", "phone": "+963110000000",
            "offers_sales": sales, "offers_rentals": True}, format="json"))
        week = [{"weekday": d, "opens": "09:00", "closes": "21:00"} for d in (0, 1, 2, 3, 5, 6)]
        self.ok(self.admin.put(f"/api/v1/branches/manage/{branch['id']}/hours/", {"days": week}, format="json"))
        return branch["id"]

    def invite(self, role: str, branch_id: int | None):
        email = f"{role.replace('_', '.')}@doctor-motors.demo"
        self.ok(self.admin.post("/api/v1/staff/", {"email": email, "full_name": ROLE_NAMES[role], "role": role,
                                                   "branch_id": branch_id}, format="json"))
        self.ok(self.client().post("/api/v1/auth/password/set/", {"token": self.token_for(email),
                                                                  "password": DEMO_PASSWORD}, format="json"))
        return self.login(email)

    def sign_up(self, email: str, name: str, lang: str):
        self.ok(self.client().post("/api/v1/auth/signup/", {"email": email, "password": DEMO_PASSWORD,
                                                            "full_name": name, "phone": "+963944000000",
                                                            "preferred_language": lang}, format="json"))
        self.ok(self.client().post("/api/v1/auth/verify-email/", {"token": self.token_for(email)}, format="json"))
        return self.login(email)

    def verify_license(self, customer) -> None:
        client, user_id = customer
        self.ok(client.patch("/api/v1/customers/me/profile/", {
            "driving_license_number": "DL-2026-0001", "driving_license_expiry": str(date.today() + timedelta(days=700)),
            "national_id": "01010101010", "city": "دمشق"}, format="json"))
        self.ok(client.post("/api/v1/customers/me/documents/", {"kind": "driving_license", "file": photo("license")},
                            format="multipart"))
        agent, _ = self.staff["rental_agent"]
        self.ok(agent.post(f"/api/v1/customers/{user_id}/verify-license/"))

    def model_ids(self, make_slug: str, model_slug: str) -> tuple[int, int]:
        makes = self.ok(self.client().get("/api/v1/catalog/makes/"))
        make = next(m for m in makes if m["slug"] == make_slug)
        models = self.ok(self.client().get(f"/api/v1/catalog/makes/{make['id']}/models/"))
        return make["id"], next(m for m in models if m["slug"] == model_slug)["id"]

    def listed_car(self, spec: dict, *, usage: str, branch: int) -> dict:
        manager, _ = self.staff["sales_manager" if usage == "sale" else "rental_manager"]
        # the demo inspector works in Damascus; elsewhere the system admin runs the check
        inspector = self.staff["inspector"][0] if branch == self.branches["damascus"] else self.admin
        make_id, model_id = self.model_ids(spec.pop("make"), spec.pop("model"))
        car = self.ok(manager.post("/api/v1/catalog/vehicles/", {
            "usage": usage, "branch_id": branch, "make_id": make_id, "model_id": model_id, "drivetrain": "fwd",
            "condition": "used", "transmission": "automatic", **spec}, format="json"))
        self.ok(manager.post(f"/api/v1/catalog/vehicles/{car['id']}/photos/", {"image": photo(spec["exterior_color"])},
                             format="multipart"))
        report = self.ok(inspector.post(f"/api/v1/catalog/vehicles/{car['id']}/inspections/",
                                        {"odometer_km": spec["mileage_km"]}, format="json"))
        checklist = self.ok(self.client().get("/api/v1/catalog/options/"))["doctor_check"]
        electric = spec["fuel_type"] in ("electric", "hybrid", "plug_in_hybrid")
        items = [{"code": item["code"],
                  "result": ("na" if cat["code"] == "ev_hybrid" and not electric else
                             "attention" if random.random() < 0.06 else "pass")}
                 for cat in checklist for item in cat["items"]]
        self.ok(inspector.put(f"/api/v1/catalog/inspections/{report['id']}/items/", {"items": items}, format="json"))
        self.ok(inspector.post(f"/api/v1/catalog/inspections/{report['id']}/complete/", {
            "summary_ar": "سيارة بحالة ممتازة.", "summary_en": "Car in excellent condition."}, format="json"))
        return self.ok(manager.post(f"/api/v1/catalog/vehicles/{car['id']}/move/", {"to_status": "available"},
                                    format="json"))

    def rentals_setup(self, cars: list[dict]) -> None:
        manager, _ = self.staff["rental_manager"]
        for car, daily in zip(cars, ("35", "45", "70"), strict=True):
            d = int(daily)
            self.ok(manager.put(f"/api/v1/rentals/manage/rates/{car['id']}/", {
                "daily": str(d), "weekly_daily": str(d - 5), "monthly_daily": str(d - 10), "deposit": "300",
                "km_per_day": 250, "extra_km_fee": "0.25", "late_hour_fee": "8"}, format="json"))
        for code, ar, en, kind, price, insurance in EXTRAS:
            self.ok(manager.post("/api/v1/rentals/manage/extras/", {
                "code": code, "name_ar": ar, "name_en": en, "kind": kind, "price": price, "is_insurance": insurance},
                format="json"))

    def offers(self) -> tuple[int, int]:
        from django.utils import timezone

        manager, _ = self.staff["sales_manager"]
        now = timezone.now()
        window = {"starts_at": (now - timedelta(days=1)).isoformat(), "ends_at": (now + timedelta(days=60)).isoformat()}
        hybrid = self.ok(manager.post("/api/v1/promotions/campaigns/", {
            "name_ar": "عرض الهايبرد", "name_en": "Hybrid month", **window,
            "rules": [{"applies_to": "sale", "kind": "percent", "value": "3", "fuel_type": "hybrid",
                       "max_discount": "1000"}]}, format="json"))
        self.ok(manager.post("/api/v1/promotions/coupons/", {
            "code": "WELCOME2026", "description": "Welcome gift", "applies_to": "sale", "kind": "fixed",
            "value": "250", "per_customer_limit": 1, **window}, format="json"))
        rental_manager, _ = self.staff["rental_manager"]
        season = self.ok(rental_manager.post("/api/v1/promotions/campaigns/", {
            "name_ar": "موسم الصيف", "name_en": "Summer season", **window,
            "rules": [{"applies_to": "rental", "kind": "percent", "value": "15", "min_rental_days": 7}]}, format="json"))
        return hybrid["id"], season["id"]

    def showcase(self, sale_cars: list[dict], hybrid_month: int, rental_season: int) -> None:
        """The six home-page offers, set the way the management sets them."""
        manager, _ = self.staff["sales_manager"]
        _corolla, rav4, ioniq, sportage, c_class, patrol = sale_cars
        slots = [
            {"kind": "vehicle", "vehicle_id": c_class["id"], "badge_ar": "فخامة", "badge_en": "Luxury",
             "subtitle_ar": "فحص دكتور ٩١ نقطة وضمان سنة", "subtitle_en": "91-point Doctor Check and a one-year warranty"},
            {"kind": "vehicle", "vehicle_id": patrol["id"], "badge_ar": "الأكثر طلبًا", "badge_en": "Most wanted",
             "cta": "test_drive"},
            {"kind": "vehicle", "vehicle_id": rav4["id"], "campaign_id": hybrid_month, "badge_ar": "عرض",
             "badge_en": "Offer"},
            {"kind": "vehicle", "vehicle_id": ioniq["id"], "badge_ar": "كهربائية", "badge_en": "Electric"},
            {"kind": "vehicle", "vehicle_id": sportage["id"]},
            {"kind": "campaign", "campaign_id": rental_season, "cta": "rent", "headline_ar": "استأجر أسبوعًا ووفّر ١٥٪",
             "headline_en": "Rent for a week, save 15%", "badge_ar": "إيجار", "badge_en": "Rental"},
        ]
        for position, slot in enumerate(slots, start=1):
            self.ok(manager.put(f"/api/v1/storefront/manage/slots/{position}/", slot, format="json"))
        self.ok(manager.put("/api/v1/storefront/manage/slots/6/image/", {"image": photo("Blue")}, format="multipart"))

    def print_accounts(self) -> None:
        print(f"  password for every demo account: {DEMO_PASSWORD}")
        print(f"  {ADMIN_EMAIL:<40} system admin")
        for role in ROLE_NAMES:
            print(f"  {role.replace('_', '.') + '@doctor-motors.demo':<40} {role}")
        for email, _name, _lang in CUSTOMERS:
            print(f"  {email:<40} customer")


def photo(label: str):
    from django.core.files.uploadedfile import SimpleUploadedFile
    from PIL import Image

    colours = {"White": (235, 235, 235), "Black": (25, 25, 25), "Silver": (190, 190, 195), "Blue": (30, 70, 160),
               "Red": (170, 25, 30), "Grey": (110, 110, 115)}
    buffer = io.BytesIO()
    Image.new("RGB", (640, 400), colours.get(label, (80, 120, 90))).save(buffer, format="JPEG")
    return SimpleUploadedFile(f"{label}.jpg", buffer.getvalue(), content_type="image/jpeg")


BRANCHES = [
    ("damascus", "فرع المزة", "Mezzeh", "دمشق", "Damascus", True),
    ("aleppo", "فرع الفرقان", "Al-Furqan", "حلب", "Aleppo", True),
    ("homs", "فرع الإنشاءات", "Al-Inshaat", "حمص", "Homs", False),
]
ROLE_NAMES = {"sales_manager": "مدير المبيعات", "rental_manager": "مدير الإيجارات", "accountant": "المحاسب",
              "sales_agent": "مندوب مبيعات", "rental_agent": "موظف الإيجار", "inspector": "فاحص السيارات"}
CUSTOMERS = [("sami@doctor-motors.demo", "سامي العلي", "ar"), ("lina@doctor-motors.demo", "Lina Haddad", "en")]
SALE_CARS = [
    {"branch": "damascus", "make": "toyota", "model": "corolla", "vin": "JTDBR32E720100001", "year": 2021,
     "body_type": "sedan", "fuel_type": "petrol", "engine_capacity_cc": 1600, "exterior_color": "White",
     "mileage_km": 42000, "list_price": "18500", "floor_price": "17200", "cost_price": "15500"},
    {"branch": "damascus", "make": "toyota", "model": "rav4", "vin": "JTMRWRFV10D100002", "year": 2022,
     "body_type": "suv", "fuel_type": "hybrid", "engine_capacity_cc": 2500, "battery_kwh": "1.6",
     "drivetrain": "awd", "exterior_color": "Silver", "mileage_km": 31000, "list_price": "31900",
     "floor_price": "30000", "cost_price": "27000"},
    {"branch": "damascus", "make": "hyundai", "model": "ioniq-5", "vin": "KM8KRDAF5NU100003", "year": 2023,
     "body_type": "crossover", "fuel_type": "electric", "transmission": "single_speed", "battery_kwh": "77.4",
     "electric_range_km": 480, "exterior_color": "Grey", "mileage_km": 12000, "list_price": "38500",
     "floor_price": "36500", "cost_price": "33000"},
    {"branch": "aleppo", "make": "kia", "model": "sportage", "vin": "KNDPM3AC5M7100004", "year": 2021,
     "body_type": "suv", "fuel_type": "diesel", "engine_capacity_cc": 2000, "exterior_color": "Black",
     "mileage_km": 58000, "list_price": "24900", "floor_price": "23500", "cost_price": "21000"},
    {"branch": "aleppo", "make": "mercedes-benz", "model": "c-class", "vin": "W1KAF4HB1MR100005", "year": 2020,
     "body_type": "sedan", "fuel_type": "petrol", "engine_capacity_cc": 2000, "drivetrain": "rwd",
     "exterior_color": "Blue", "mileage_km": 66000, "list_price": "33500", "floor_price": "31500",
     "cost_price": "28500"},
    {"branch": "damascus", "make": "nissan", "model": "patrol", "vin": "JN8AY2NC7L9100006", "year": 2019,
     "body_type": "suv", "fuel_type": "petrol", "engine_capacity_cc": 5600, "cylinders": 8, "drivetrain": "4wd",
     "exterior_color": "White", "mileage_km": 98000, "list_price": "42000", "floor_price": "39500",
     "cost_price": "36000"},
]
RENTAL_CARS = [
    {"make": "kia", "model": "picanto", "vin": "KNABE512AMT100007", "year": 2022, "body_type": "hatchback",
     "fuel_type": "petrol", "engine_capacity_cc": 1200, "exterior_color": "Red", "mileage_km": 25000},
    {"make": "toyota", "model": "corolla", "vin": "JTDBR32E720100008", "year": 2022, "body_type": "sedan",
     "fuel_type": "hybrid", "engine_capacity_cc": 1800, "battery_kwh": "1.3", "exterior_color": "White",
     "mileage_km": 30000},
    {"make": "hyundai", "model": "santa-fe", "vin": "5NMS3DAJ1NH100009", "year": 2022, "body_type": "suv",
     "fuel_type": "diesel", "engine_capacity_cc": 2200, "drivetrain": "awd", "exterior_color": "Black",
     "mileage_km": 41000},
]
EXTRAS = [
    ("gps", "جهاز ملاحة", "GPS navigation", "per_day", "4", False),
    ("child-seat", "كرسي أطفال", "Child seat", "per_day", "5", False),
    ("extra-driver", "سائق إضافي", "Additional driver", "per_booking", "20", False),
    ("full-cover", "تأمين شامل", "Full insurance cover", "per_day", "12", True),
]

if __name__ == "__main__":
    main()
