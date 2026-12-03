"""A realistic Doctor Motors, five months of business:  python -m tools.demo.seed_realistic --reset

Development only (refuses to run unless DJANGO_DEBUG is on). Like seed_demo, everything goes through the real HTTP
API, so every business rule applies. The clock is moved with time-machine while the history is written: a car bought
in August is listed in August, sold in October with its test drive, deposit, contract, payment and handover on the
right days, and rentals are picked up and returned on their dates. What is still open "today" (new leads, cars out
on rent, deals waiting for a signature, sell requests waiting for an offer ...) is consistent with today's date.

Needs the photos first:  python -I tools/demo/fetch_photos.py   (Wikimedia Commons, credited in photos/CREDITS.md)
--reset empties the database and the uploaded media first. The demo accounts keep the seed_demo e-mails and password.
"""
import io
import json
import os
import random
import shutil
import sys
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from tools.demo.realistic_data import (BRANCHES, COLOURS, CUSTOMERS, EXTRAS, FEATURES, HOLIDAYS, HOURS, LEAD_MESSAGES,
                                       LEAD_NAMES, OFF_ROAD, RENTAL_CARS, SALE_CARS, SELL_REQUESTS, STAFF)
from tools.demo.seed_demo import ADMIN_EMAIL, DEMO_PASSWORD, Demo

PHOTOS = Path(__file__).resolve().parent / "photos"
# Commons file title -> colour key of the car in it, "int" for a cabin shot, "x" when the photo is not used.
PHOTO_TAGS: dict[str, dict[str, str]] = json.loads((Path(__file__).resolve().parent / "photo_tags.json")
                                                   .read_text(encoding="utf-8"))
DOMAIN = "doctor-motors.demo"
DAYS_OF_HISTORY = 150
FRIDAY = 4
rng = random.Random(2026)


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django

    django.setup()
    from django.conf import settings

    if not settings.DEBUG:
        raise SystemExit("seed_realistic runs with DJANGO_DEBUG=true only.")
    if not (PHOTOS / "CREDITS.md").exists():
        raise SystemExit("Download the photos first:  python -I tools/demo/fetch_photos.py")
    if "--reset" in sys.argv:
        reset(settings)
    Realistic().run()


def reset(settings) -> None:
    """Empty every table (schema stays) and the uploaded files."""
    from django.core.management import call_command

    call_command("flush", interactive=False, verbosity=0)
    for root in (Path(settings.MEDIA_ROOT), Path(getattr(settings, "PRIVATE_MEDIA_ROOT", settings.MEDIA_ROOT))):
        if root.exists():
            for child in root.iterdir():
                if child.is_dir():
                    shutil.rmtree(child, ignore_errors=True)
    print("Database and media emptied.")


class Realistic(Demo):
    def __init__(self) -> None:
        super().__init__()
        import time_machine
        from django.conf import settings

        self.time_machine = time_machine
        self.tz = ZoneInfo(settings.TIME_ZONE)
        self.today = datetime.now(self.tz).date()
        self.start = self.today - timedelta(days=DAYS_OF_HISTORY)
        self.sessions: dict[str, tuple] = {}
        self.odometer: dict[int, int] = {}
        self.busy: dict[int, list[tuple[datetime, datetime]]] = {}
        self.counts: dict[str, int] = {}

    # ---- clock --------------------------------------------------------------------------------------------
    def moment(self, day: date, hour: int = 10, minute: int = 0) -> datetime:
        return datetime.combine(day, time(hour, minute), tzinfo=self.tz)

    @contextmanager
    def at(self, day: date, hour: int = 10, minute: int = 0):
        """Run the block as if it were that day and time (tokens are issued for that moment)."""
        self.sessions = {}
        when = self.moment(day, hour, minute)
        latest = datetime.now(self.tz) - timedelta(minutes=2)
        if when > latest:  # never write the future: "today at 16:00" run in the morning becomes "just now"
            when = latest
        with self.time_machine.travel(when, tick=True):
            yield
        self.sessions = {}

    @staticmethod
    def open_day(day: date) -> date:
        return day + timedelta(days=1) if day.weekday() == FRIDAY else day

    def as_(self, email: str):
        if email not in self.sessions:
            self.sessions[email] = self.login(email)
        return self.sessions[email]

    def count(self, what: str, n: int = 1) -> None:
        self.counts[what] = self.counts.get(what, 0) + n

    # ---- the run --------------------------------------------------------------------------------------------
    def run(self) -> None:
        from django.contrib.auth import get_user_model

        if get_user_model().objects.filter(email=ADMIN_EMAIL).exists():
            raise SystemExit("There is data already. Run with --reset to start from an empty database.")
        print(f"Writing {DAYS_OF_HISTORY} days of history, {self.start} -> {self.today} ...")
        with self.at(self.start, 8):
            self.company()
        self.sign_up_customers()
        self.stock_and_history()
        self.present()
        self.report()

    # ---- the company ----------------------------------------------------------------------------------------
    def company(self) -> None:
        from django.core.management import call_command

        call_command("seed_catalog", stdout=io.StringIO())
        call_command("create_system_admin", email=ADMIN_EMAIL, full_name="مدير النظام", password=DEMO_PASSWORD,
                     stdout=io.StringIO())
        admin = self.admin_client()
        self.branch_ids: dict[str, int] = {}
        for code, name_ar, name_en, city_ar, city_en, addr_ar, addr_en, phone, lat, lng, sales, rentals in BRANCHES:
            branch = self.ok(admin.post("/api/v1/branches/manage/", {
                "code": code, "name_ar": name_ar, "name_en": name_en, "city_ar": city_ar, "city_en": city_en,
                "address_ar": addr_ar, "address_en": addr_en, "phone": phone, "email": f"{code}@{DOMAIN}",
                "latitude": lat, "longitude": lng, "offers_sales": sales, "offers_rentals": rentals}, format="json"))
            self.branch_ids[code] = branch["id"]
            self.ok(admin.put(f"/api/v1/branches/manage/{branch['id']}/hours/", {"days": HOURS}, format="json"))
            for month_day, h_ar, h_en in HOLIDAYS:
                when = date.fromisoformat(f"{self.today.year}-{month_day}")
                if when < self.today:
                    when = date.fromisoformat(f"{self.today.year + 1}-{month_day}")
                self.ok(admin.post("/api/v1/branches/manage/holidays/", {
                    "branch_id": branch["id"], "date": str(when), "name_ar": h_ar, "name_en": h_en}, format="json"))
        self.staff_email: dict[str, list[str]] = {}
        self.branch_staff: dict[tuple[str, str], str] = {}
        for role, local, name, branch in STAFF:
            email = f"{local}@{DOMAIN}"
            self.ok(admin.post("/api/v1/staff/", {"email": email, "full_name": name, "role": role,
                                                  "branch_id": self.branch_ids[branch] if branch else None},
                               format="json"))
            self.ok(self.client().post("/api/v1/auth/password/set/", {"token": self.token_for(email),
                                                                      "password": DEMO_PASSWORD}, format="json"))
            self.staff_email.setdefault(role, []).append(email)
            if branch:
                self.branch_staff.setdefault((role, branch), email)
        rental_manager = self.as_(self.manager("rental"))[0]
        for energy, price in FUEL_PRICES.items():  # --reset empties the table the migration filled
            self.ok(rental_manager.put(f"/api/v1/rentals/manage/fuel-prices/{energy}/", {"price": price}, format="json"))
        for code, ar, en, kind, price, insurance in EXTRAS:
            self.ok(rental_manager.post("/api/v1/rentals/manage/extras/", {
                "code": code, "name_ar": ar, "name_en": en, "kind": kind, "price": price, "is_insurance": insurance},
                format="json"))
        makes = self.ok(self.client().get("/api/v1/catalog/makes/"))
        self.makes = {m["slug"]: m for m in makes}
        self.models: dict[tuple[str, str], dict] = {}
        for make in makes:
            for model in self.ok(self.client().get(f"/api/v1/catalog/makes/{make['id']}/models/")):
                self.models[(make["slug"], model["slug"])] = model
        self.checklist = self.ok(self.client().get("/api/v1/catalog/options/"))["doctor_check"]

    def admin_client(self):
        return self.as_(ADMIN_EMAIL)[0]

    def manager(self, kind: str) -> str:
        return self.staff_email["sales_manager" if kind == "sales" else "rental_manager"][0]

    def branch_person(self, role: str, branch: str, fallback: str) -> str:
        return self.branch_staff.get((role, branch)) or fallback

    def sales_agent(self, branch: str) -> str:
        return self.branch_person("sales_agent", branch, self.manager("sales"))

    def rental_agent(self, branch: str) -> str:
        return self.branch_person("rental_agent", branch, self.manager("rental"))

    def inspector(self, branch: str) -> str:
        return self.branch_person("inspector", branch, ADMIN_EMAIL)

    # ---- customers ------------------------------------------------------------------------------------------
    def sign_up_customers(self) -> None:
        self.customers: list[dict] = []
        for index, (local, name, lang, city, phone) in enumerate(CUSTOMERS):
            day = self.open_day(self.start + timedelta(days=min(index * 3, DAYS_OF_HISTORY - 20)))
            email = f"{local}@{DOMAIN}"
            with self.at(day, 9 + index % 8, 15):
                self.ok(self.client().post("/api/v1/auth/signup/", {
                    "email": email, "password": DEMO_PASSWORD, "full_name": name, "phone": phone,
                    "preferred_language": lang}, format="json"))
                self.ok(self.client().post("/api/v1/auth/verify-email/", {"token": self.token_for(email)},
                                           format="json"))
                client, user_id = self.as_(email)
                self.ok(client.patch("/api/v1/customers/me/profile/", {
                    "national_id": f"0{rng.randint(1000000000, 9999999999)}",
                    "date_of_birth": str(date(rng.randint(1968, 2002), rng.randint(1, 12), rng.randint(1, 28))),
                    "city": city, "driving_license_number": f"SY-{rng.randint(100000, 999999)}",
                    "driving_license_expiry": str(self.today + timedelta(days=rng.randint(300, 2500)))},
                    format="json"))
                self.ok(client.post("/api/v1/customers/me/documents/", {"kind": "driving_license",
                                                                        "file": license_scan(name)},
                                    format="multipart"))
                if index % 9 != 8:  # a few licences still wait for a check at the counter
                    manager = self.as_(self.manager("sales"))[0]
                    self.ok(manager.post(f"/api/v1/customers/{user_id}/verify-license/"))
            self.customers.append({"email": email, "id": user_id, "name": name, "joined": day,
                                   "verified": index % 9 != 8, "busy_until": day})
        self.count("customers", len(self.customers))

    def customer_free(self, day: date, *, verified: bool = True, exclude=()) -> dict:
        pool = [c for c in self.customers if c["joined"] < day and c["busy_until"] < day
                and (c["verified"] or not verified) and c["email"] not in exclude]
        if not pool:
            pool = [c for c in self.customers if c["joined"] < day and (c["verified"] or not verified)]
        return rng.choice(pool)

    # ---- stock ----------------------------------------------------------------------------------------------
    def tagged(self, group: str) -> list[tuple[dict, str]]:
        """The group's photos with their tag (a colour key, "int" for the cabin); unusable ones are left out."""
        credits = json.loads((PHOTOS / group / "credits.json").read_text(encoding="utf-8"))
        tags = PHOTO_TAGS.get(group, {})
        return [(c, tags[c["title"]]) for c in credits if tags.get(c["title"], "x") != "x"]

    def paint(self, specs: list[dict]) -> None:
        """Give each car the colour of a car in its photos, spreading the cars of one model over its colours."""
        used: dict[str, int] = {}
        for spec in specs:
            colours: dict[str, int] = {}
            for _credit, tag in self.tagged(spec["group"]):
                if tag in COLOURS:
                    colours[tag] = colours.get(tag, 0) + 1
            if not colours:
                raise SystemExit(f"No usable photos for {spec['group']}: tag them in photo_tags.json")
            ranked = sorted(colours, key=lambda c: -colours[c])
            spec["colour"] = ranked[used.get(spec["group"], 0) % len(ranked)]
            used[spec["group"]] = used.get(spec["group"], 0) + 1

    def cabins(self, spec: dict) -> list[dict]:
        return [c for c, tag in self.tagged(spec["group"]) if tag == "int"]

    def photos_of(self, spec: dict, count: int) -> list[tuple[Path, dict]]:
        """Cover and further shots of the same colour, then one cabin photo."""
        photos = self.tagged(spec["group"])
        same = [c for c, tag in photos if tag == spec["colour"]]
        cabin = [c for c, tag in photos if tag == "int"]
        chosen = [*same[: count - (1 if cabin else 0)], *cabin[:1]]
        return [(PHOTOS / spec["group"] / c["file"], c) for c in chosen]

    def describe(self, spec: dict) -> tuple[str, str]:
        make = self.makes[spec["make"]]
        model = self.models[(spec["make"], spec["model"])]
        colour_ar, colour_en, _ = COLOURS[spec["colour"]]
        fuel_ar = {"petrol": "بنزين", "diesel": "ديزل", "hybrid": "هايبرد", "mild_hybrid": "هايبرد خفيف",
                   "electric": "كهربائية بالكامل"}.get(spec["fuel_type"], spec["fuel_type"])
        km = f"{spec['mileage_km']:,}"
        if spec["fuel_type"] == "electric":
            power_ar = f"بطارية {spec['battery_kwh']} ك.و.س ومدى يصل إلى {spec['electric_range_km']} كم"
            power_en = f"a {spec['battery_kwh']} kWh battery and up to {spec['electric_range_km']} km of range"
        else:
            litres = f"{spec['engine_capacity_cc'] / 1000:.1f}"
            power_ar = f"محرك {litres} لتر بقوة {spec['horsepower']} حصان"
            power_en = f"a {litres} L engine with {spec['horsepower']} hp"
        owners = spec["previous_owners"]
        history_ar = "مالك واحد" if owners <= 1 else f"{owners} مالكين سابقين"
        history_en = "one owner" if owners <= 1 else f"{owners} previous owners"
        clean_ar = "بدون حوادث، طلاء أصلي" if spec["accident_history"] == "none" else "حادث بسيط مُصلح بالكامل ومذكور في تقرير الفحص"
        clean_en = "no accidents, original paint" if spec["accident_history"] == "none" else "a minor repaired accident, documented in the inspection report"
        ar = (f"{make['name_ar']} {model['name_ar']} {spec['year']} فئة {spec['trim']} بلون {colour_ar}، {fuel_ar} مع {power_ar}. "
              f"الممشى {km} كم، {history_ar}، {clean_ar}، وسجل صيانة منتظم.\n"
              f"اجتازت السيارة فحص دكتور موتورز المكوّن من ٩١ نقطة، والتقرير الكامل متاح مع صور السيارة. "
              f"نقبل التبديل ويتوفر التقسيط حتى ٦٠ شهراً.")
        en = (f"{make['name_en']} {model['name_en']} {spec['year']} {spec['trim']} in {colour_en.lower()}, {power_en}. "
              f"{km} km, {history_en}, {clean_en}, with a regular service history.\n"
              f"Passed the 91-point Doctor Check; the full report and photos are on this page. "
              f"Trade-ins welcome, installments up to 60 months.")
        return ar, en

    def new_car(self, spec: dict, *, usage: str, vin: str, day: date, list_it: bool = True) -> dict:
        """Create, photograph, inspect and list a car on `day` (call inside `at`)."""
        branch = spec["branch"]
        manager = self.as_(self.manager("sales" if usage == "sale" else "rental"))[0]
        make = self.makes[spec["make"]]
        model = self.models[(spec["make"], spec["model"])]
        colour_ar, colour_en, hex_ = COLOURS[spec["colour"]]
        features = list(FEATURES[spec["level"]]) + (OFF_ROAD if spec["off_road"] else [])
        if spec["drivetrain"] in ("awd", "4wd") and not spec["off_road"]:
            features.append("roof_rails")
        if spec["seats"] >= 7:
            features += ["third_row", "rear_ac"]
        if spec["fuel_type"] == "electric":
            features = [f for f in features if f not in ("tow_hitch",)] + ["digital_cluster"]
        price = Decimal(spec["price"])
        description_ar, description_en = self.describe(spec)
        body = {
            "usage": usage, "branch_id": self.branch_ids[branch], "make_id": make["id"], "model_id": model["id"],
            "vin": vin, "plate_number": plate(branch), "trim": spec["trim"], "year": spec["year"],
            "body_type": spec["body_type"], "condition": "used", "regional_spec": spec["regional_spec"],
            "fuel_type": spec["fuel_type"], "transmission": spec["transmission"], "drivetrain": spec["drivetrain"],
            "doors": spec["doors"], "seats": spec["seats"], "exterior_color": colour_en, "exterior_color_hex": hex_,
            "interior_color": spec["interior"][1], "interior_material": spec["interior_material"],
            "mileage_km": spec["mileage_km"], "previous_owners": spec["previous_owners"],
            "accident_history": spec["accident_history"], "paint_condition": spec["paint_condition"],
            "service_history": True, "description_ar": description_ar, "description_en": description_en,
            "is_featured": spec["is_featured"], "source": "dealer_import", "acquired_on": str(day),
            "features": sorted(set(features)),
            "extra_specs": [{"label_ar": "عدد المفاتيح", "label_en": "Keys", "value": "2"},
                            {"label_ar": "اللون بالعربية", "label_en": "Colour (Arabic)", "value": colour_ar}],
        }
        for key in ("gears", "engine_capacity_cc", "cylinders", "horsepower", "torque_nm", "battery_kwh",
                    "electric_range_km", "fuel_consumption_l_100km", "energy_consumption_kwh_100km", "top_speed_kmh",
                    "acceleration_0_100_s"):
            if spec.get(key) is not None:
                body[key] = spec[key]
        if usage == "sale":
            body.update({"list_price": str(price), "floor_price": str(round_to(price * Decimal("0.95"), 100)),
                         "cost_price": str(round_to(price * Decimal("0.86"), 100))})
            if spec["warranty_months"]:
                body["warranty_until"] = str(day + timedelta(days=30 * spec["warranty_months"]))
                body["warranty_km"] = spec["mileage_km"] + 20000
        vehicle = self.ok(manager.post("/api/v1/catalog/vehicles/", body, format="json"))
        for index, (path, credit) in enumerate(self.photos_of(spec, 5 if usage == "sale" else 3)):
            caption = "المقصورة / Interior" if index and credit in self.cabins(spec) else ""
            self.ok(manager.post(f"/api/v1/catalog/vehicles/{vehicle['id']}/photos/", {
                "image": upload(path), "caption": caption, "is_cover": index == 0}, format="multipart"))
        self.odometer[vehicle["id"]] = spec["mileage_km"]
        if list_it:
            self.inspect(vehicle["id"], spec, branch)
            vehicle = self.ok(manager.post(f"/api/v1/catalog/vehicles/{vehicle['id']}/move/",
                                           {"to_status": "available"}, format="json"))
        return vehicle

    def inspect(self, vehicle_id: int, spec: dict, branch: str) -> None:
        inspector = self.as_(self.inspector(branch))[0]
        report = self.ok(inspector.post(f"/api/v1/catalog/vehicles/{vehicle_id}/inspections/",
                                        {"odometer_km": self.odometer.get(vehicle_id, spec["mileage_km"])},
                                        format="json"))
        electric = spec["fuel_type"] in ("electric", "hybrid", "plug_in_hybrid", "mild_hybrid")
        worn = 0.03 + min(spec["mileage_km"], 150000) / 1500000  # older cars show more wear
        items = []
        for category in self.checklist:
            for item in category["items"]:
                result = "na" if category["code"] == "ev_hybrid" and not electric else \
                    "attention" if rng.random() < worn else "pass"
                note = ""
                if result == "attention":
                    note = rng.choice(["تآكل طبيعي، يُنصح بالمتابعة عند الصيانة القادمة.",
                                       "خدوش سطحية بسيطة.", "يحتاج تبديلاً خلال 5000 كم تقريباً.",
                                       "Normal wear, check at the next service."])
                items.append({"code": item["code"], "result": result, "note": note})
        self.ok(inspector.put(f"/api/v1/catalog/inspections/{report['id']}/items/", {"items": items}, format="json"))
        summary_ar = "حالة ممتازة عامة، لا ملاحظات جوهرية." if worn < 0.08 else "حالة جيدة جداً مع بعض علامات الاستخدام الطبيعية المذكورة في التقرير."
        summary_en = "Excellent overall, nothing significant." if worn < 0.08 else "Very good overall, with the normal signs of use listed in the report."
        self.ok(inspector.post(f"/api/v1/catalog/inspections/{report['id']}/complete/",
                               {"summary_ar": summary_ar, "summary_en": summary_en}, format="json"))

    # ---- money ----------------------------------------------------------------------------------------------
    def pay_online(self, email: str, invoice_id: int) -> None:
        client = self.as_(email)[0]
        payment = self.ok(client.post(f"/api/v1/billing/me/invoices/{invoice_id}/checkout/",
                                      {"return_path": "/account/payments"}, format="json"))
        self.ok(client.post(f"/api/v1/billing/me/payments/{payment['id']}/confirm/"))

    def pay_at_branch(self, invoice_id: int, method: str, amount: str | None = None) -> None:
        accountant = self.as_(self.staff_email["accountant"][0])[0]
        invoice = self.ok(accountant.get(f"/api/v1/billing/invoices/{invoice_id}/"))
        self.ok(accountant.post(f"/api/v1/billing/invoices/{invoice_id}/payments/", {
            "amount": amount or invoice["balance"], "method": method,
            "reference": f"{method[:3].upper()}-{rng.randint(10000, 99999)}"}, format="json"))

    # ---- history --------------------------------------------------------------------------------------------
    def stock_and_history(self) -> None:
        """Cars arrive over the months; some are sold, rental cars go out and come back."""
        self.sale_cars: list[dict] = []
        cars = [dict(spec) for spec in SALE_CARS]
        rng.shuffle(cars)
        self.paint(cars)
        # rental fleet first: it has been working since the start
        self.fleet: list[dict] = []
        rental_specs = [dict(spec) for spec, _daily in RENTAL_CARS]
        self.paint(rental_specs)
        for index, (spec, (_spec, daily)) in enumerate(zip(rental_specs, RENTAL_CARS, strict=True)):
            day = self.open_day(self.start + timedelta(days=1 + index % 4))
            with self.at(day, 9, 30):
                vehicle = self.new_car(spec, usage="rental", vin=vin_for(spec, 500 + index), day=day)
                d = Decimal(daily)
                manager = self.as_(self.manager("rental"))[0]
                self.ok(manager.put(f"/api/v1/rentals/manage/rates/{vehicle['id']}/", {
                    "daily": str(d), "weekly_daily": str(round_to(d * Decimal("0.88"), 1)),
                    "monthly_daily": str(round_to(d * Decimal("0.75"), 1)), "deposit": "300" if d < 60 else "500",
                    "km_per_day": 250, "extra_km_fee": "0.15", "late_hour_fee": "10", "min_days": 1,
                    "is_bookable": True, **driving_terms(spec)}, format="json"))
            self.fleet.append({"id": vehicle["id"], "spec": spec, "branch": spec["branch"], "daily": daily})
            self.busy[vehicle["id"]] = []
        self.count("rental cars", len(self.fleet))

        # sale stock arrives in waves; about a third is sold before today
        sold_plan = set(range(0, len(cars), 3))
        for index, spec in enumerate(cars):
            arrival = self.open_day(self.start + timedelta(days=2 + (index * 140) // len(cars)))
            if arrival >= self.today - timedelta(days=2):
                arrival = self.open_day(self.today - timedelta(days=3))
            with self.at(arrival, 11, 0):
                vehicle = self.new_car(spec, usage="sale", vin=vin_for(spec, index), day=arrival)
            entry = {"id": vehicle["id"], "spec": spec, "branch": spec["branch"], "arrived": arrival,
                     "price": Decimal(spec["price"]), "state": "available"}
            self.sale_cars.append(entry)
            if index in sold_plan and arrival < self.today - timedelta(days=20):
                sale_day = self.open_day(arrival + timedelta(days=rng.randint(8, 40)))
                if sale_day < self.today - timedelta(days=6):
                    entry["sale_day"] = sale_day
        self.count("cars for sale", len(self.sale_cars))

        for entry in sorted((e for e in self.sale_cars if e.get("sale_day")), key=lambda e: e["sale_day"]):
            self.sell(entry, entry["sale_day"], installments=rng.random() < 0.35)
        self.rental_history()
        self.buying_history()
        self.lead_history()

    def sell(self, entry: dict, day: date, *, installments: bool = False, stop_at: str = "delivered",
             below_floor: bool = False, coupon: str | None = None) -> dict | None:
        """The whole sale: lead, test drive, deposit, deal, contract, payment, handover."""
        customer = self.customer_free(day)
        customer["busy_until"] = day + timedelta(days=6)
        branch = entry["branch"]
        agent = self.sales_agent(branch)
        price = entry["price"]
        with self.at(day, 10, 5):
            client = self.as_(agent)[0]
            lead = self.ok(client.post("/api/v1/sales/leads/", {
                "branch_id": self.branch_ids[branch], "full_name": customer["name"],
                "phone": f"+963 9{rng.randint(10, 99)} {rng.randint(100, 999)} {rng.randint(100, 999)}",
                "email": customer["email"], "source": rng.choice(["website", "walk_in", "phone", "whatsapp", "social"]),
                "message": rng.choice(LEAD_MESSAGES), "vehicle_id": entry["id"], "customer_user_id": customer["id"]},
                format="json"))
            self.ok(client.patch(f"/api/v1/sales/leads/{lead['id']}/", {"status": "contacted",
                                                                       "notes": "تم التواصل هاتفياً وتحديد موعد تجربة."},
                                 format="json"))
            drive = self.ok(self.as_(customer["email"])[0].post("/api/v1/sales/me/test-drives/", {
                "vehicle_id": entry["id"], "starts_at": self.moment(day, 13).isoformat()}, format="json"))
            self.ok(client.post(f"/api/v1/sales/test-drives/{drive['id']}/move/", {"to_status": "confirmed"},
                                format="json"))
        with self.at(day, 13, 45):
            client = self.as_(agent)[0]
            self.ok(client.post(f"/api/v1/sales/test-drives/{drive['id']}/move/", {
                "to_status": "completed", "feedback": rng.choice([
                    "أعجبته السيارة، يريد مناقشة السعر.", "تجربة ممتازة، مهتم جداً.",
                    "مرتاح للقيادة، يسأل عن التقسيط.", "Liked it a lot, wants to bring a family member."])},
                format="json"))
            self.ok(client.patch(f"/api/v1/sales/leads/{lead['id']}/", {"status": "negotiating"}, format="json"))
        if stop_at == "drive":
            return None
        deal_day = self.open_day(day + timedelta(days=1))
        with self.at(deal_day, 10, 20):
            reservation = self.ok(self.as_(customer["email"])[0].post("/api/v1/sales/me/reservations/",
                                                                     {"vehicle_id": entry["id"]}, format="json"))
            self.pay_online(customer["email"], reservation["invoice_id"])
            if stop_at == "reserved":
                entry["state"] = "reserved"
                return reservation
            client = self.as_(agent)[0]
            deal = self.ok(client.post("/api/v1/sales/deals/", {
                "customer_user_id": customer["id"], "vehicle_id": entry["id"], "reservation_id": reservation["id"]},
                format="json"))
            if stop_at == "draft":
                entry["state"] = "deal"
                return deal
            discount = Decimal(rng.choice([0, 0, 200, 300, 500]))
            agreed = round_to(price * Decimal("0.93"), 100) if below_floor else price - discount
            terms = {"agreed_price": str(agreed)}
            if coupon:
                terms["coupon_code"] = coupon
            if installments:
                down = round_to(agreed * Decimal(rng.choice(["0.3", "0.4", "0.5"])), 100)
                terms.update({"payment_type": "installments", "down_payment": str(down),
                              "months": rng.choice([12, 24, 36]), "annual_rate_percent": "8.5"})
            else:
                terms["payment_type"] = "full"
            self.ok(client.post(f"/api/v1/sales/deals/{deal['id']}/terms/", terms, format="json"))
            if below_floor:
                self.ok(client.post(f"/api/v1/sales/deals/{deal['id']}/request-approval/"))
                if stop_at == "approval":
                    entry["state"] = "deal"
                    return deal
                self.ok(self.as_(self.manager("sales"))[0].post(f"/api/v1/sales/deals/{deal['id']}/decision/", {
                    "approve": True, "note": "زبون دائم، موافق على السعر."}, format="json"))
            self.ok(client.post(f"/api/v1/sales/deals/{deal['id']}/contract/"))
            if stop_at == "contract":
                entry["state"] = "deal"
                return deal
        with self.at(deal_day, 16, 10):
            mine = self.ok(self.as_(customer["email"])[0].get("/api/v1/sales/me/deals/"))
            signed = next(d for d in mine if d["id"] == deal["id"])
            self.ok(self.as_(customer["email"])[0].post(f"/api/v1/sales/me/deals/{deal['id']}/sign/",
                                                       {"contract_sha256": signed["contract_sha256"]}, format="json"))
            if stop_at == "signed":
                entry["state"] = "deal"
                return deal
        pay_day = self.open_day(deal_day + timedelta(days=1))
        with self.at(pay_day, 11, 30):
            staff_view = self.ok(self.as_(agent)[0].get(f"/api/v1/sales/deals/{deal['id']}/"))
            self.pay_at_branch(staff_view["invoice_id"], rng.choice(["bank_transfer", "bank_transfer", "cash"]))
        hand_day = self.open_day(pay_day + timedelta(days=1))
        with self.at(hand_day, 12, 0):
            client = self.as_(agent)[0]
            self.ok(client.post(f"/api/v1/sales/deals/{deal['id']}/deliver/", {"checklist": {
                "keys": True, "registration_papers": True, "doctor_check_report": True, "features_explained": True}},
                format="json"))
            self.ok(client.patch(f"/api/v1/sales/leads/{lead['id']}/", {"status": "won"}, format="json"))
        entry["state"] = "sold"
        self.count("cars sold")
        if installments:
            self.installments_paid(customer, deal["id"], agent)
        return deal

    def installments_paid(self, customer: dict, deal_id: int, agent: str) -> None:
        """Monthly installments already due are paid on (or a little after) their due date."""
        with self.at(self.today, 7):
            plans = self.ok(self.as_(customer["email"])[0].get("/api/v1/billing/me/installment-plans/"))
        for plan in plans:
            for row in plan["installments"]:
                due = date.fromisoformat(row["due_date"])
                invoice = row.get("invoice") or {}
                if due >= self.today or not invoice or invoice.get("status") == "paid":
                    continue
                if rng.random() < 0.12:
                    continue  # this one is late: it stays overdue
                pay_day = self.open_day(due + timedelta(days=rng.choice([0, 0, 1, 2, 3])))
                if pay_day >= self.today:
                    continue
                with self.at(pay_day, 12):
                    if rng.random() < 0.5:
                        self.pay_online(customer["email"], invoice["id"])
                    else:
                        self.pay_at_branch(invoice["id"], "cash")
                self.count("installments paid")

    def rental_history(self) -> None:
        """Each rental car goes out every few days for 2-10 days, from the start until last week."""
        for car_entry in self.fleet:
            day = self.open_day(self.start + timedelta(days=6 + rng.randint(0, 6)))
            while day < self.today - timedelta(days=9):
                days = rng.choice([2, 3, 3, 4, 5, 7, 7, 10])
                end = self.open_day(day + timedelta(days=days))
                if end >= self.today - timedelta(days=1):
                    break
                self.rent(car_entry, day, end, finish=True)
                day = self.open_day(end + timedelta(days=rng.randint(1, 8)))

    def rent(self, car_entry: dict, pickup: date, back: date, *, finish: bool = True, go_out: bool = True,
             booked_on: date | None = None) -> dict:
        customer = self.customer_free(pickup)
        customer["busy_until"] = back
        branch = car_entry["branch"]
        branch_id = self.branch_ids[branch]
        extras = {}
        if rng.random() < 0.55:
            extras["full-cover"] = 1
        if rng.random() < 0.2:
            extras["child-seat"] = 1
        if rng.random() < 0.15:
            extras["gps"] = 1
        if rng.random() < 0.1:
            extras["extra-driver"] = 1
        booked_on = booked_on or self.open_day(pickup - timedelta(days=rng.randint(1, 6)))
        if booked_on >= pickup:
            booked_on = pickup
        with self.at(booked_on, 9, 0):
            booking = self.ok(self.as_(customer["email"])[0].post("/api/v1/rentals/me/bookings/", {
                "vehicle_id": car_entry["id"], "pickup_branch_id": branch_id, "return_branch_id": branch_id,
                "pickup_at": self.moment(pickup, 10).isoformat(), "return_at": self.moment(back, 10).isoformat(),
                "extras": extras}, format="json"))
            self.pay_online(customer["email"], booking["invoice_id"])
            self.pay_online(customer["email"], booking["deposit_invoice_id"])
        self.count("rental bookings")
        if not go_out:
            return booking
        agent = self.rental_agent(branch)
        with self.at(pickup, 10, 5):
            self.ok(self.as_(agent)[0].post(f"/api/v1/rentals/bookings/{booking['id']}/check-out/", {
                "odometer_km": self.odometer[car_entry["id"]], "fuel_eighths": 8,
                "damage_notes": rng.choice(["", "", "خدش صغير قديم على الصدام الخلفي."])}, format="json"))
        if not finish:
            return booking
        days = (back - pickup).days
        driven = sum(rng.randint(60, 280) for _ in range(days))
        self.odometer[car_entry["id"]] += driven
        damage = rng.random() < 0.06
        with self.at(back, 10, rng.choice([15, 30, 45])):
            self.ok(self.as_(agent)[0].post(f"/api/v1/rentals/bookings/{booking['id']}/check-in/", {
                "odometer_km": self.odometer[car_entry["id"]], "fuel_eighths": rng.choice([8, 8, 8, 7, 6]),
                "damage_notes": "كسر في مرآة الجانب الأيمن." if damage else "",
                **({"damage_amount": "120"} if damage else {})}, format="json"))
            if damage:
                self.count("damage charges")
        self.count("rentals returned")
        return booking

    def buying_history(self) -> None:
        """People sold us their cars: inspection, appraisal, offer, purchase (or a no)."""
        manager_email = self.manager("sales")
        for index, (make, model, year, km, fuel, gearbox, colour, condition, asking) in enumerate(SELL_REQUESTS[:7]):
            day = self.open_day(self.start + timedelta(days=20 + index * 17))
            customer = self.customer_free(day, verified=False)
            branch = rng.choice(["damascus", "aleppo", "latakia", "damascus-kafarsouseh"])
            request = self.sell_request(customer, day, branch, make, model, year, km, fuel, gearbox, colour,
                                        condition, asking)
            appraisal = self.appraise(request, day, branch, km, asking)
            outcome = "rejected" if index in (2, 5) else "bought"
            with self.at(self.open_day(day + timedelta(days=3)), 18):
                self.ok(self.as_(customer["email"])[0].post(
                    f"/api/v1/acquisitions/me/requests/{request['id']}/offer/answer/",
                    {"accept": outcome == "bought"}, format="json"))
            if outcome != "bought":
                self.count("offers turned down")
                continue
            with self.at(self.open_day(day + timedelta(days=4)), 11):
                bought = self.ok(self.as_(manager_email)[0].post(
                    f"/api/v1/acquisitions/requests/{request['id']}/complete/", {
                        "vin": vin_from(make, 900 + index), "body_type": self.models[(make, model)]["body_type"] or "sedan",
                        "drivetrain": "4wd" if model == "land-cruiser" else "fwd", "exterior_color": colour,
                        "engine_capacity_cc": ENGINE_CC.get(model, 1600)}, format="json"))
                del bought
                payables = self.ok(self.as_(self.staff_email["accountant"][0])[0].get(
                    "/api/v1/billing/payables/?status=open"))
                for payable in payables:
                    if payable["kind"] == "vehicle_purchase":
                        self.ok(self.as_(self.staff_email["accountant"][0])[0].post(
                            f"/api/v1/billing/payables/{payable['id']}/pay/", {
                                "method": "bank_transfer", "reference": f"TRF-{rng.randint(100000, 999999)}"},
                            format="json"))
            self.count("cars bought from people")
            del appraisal

    def sell_request(self, customer, day, branch, make, model, year, km, fuel, gearbox, colour, condition, asking,
                     purpose: str = "sell") -> dict:
        with self.at(day, 19, 30):
            return self.ok(self.as_(customer["email"])[0].post("/api/v1/acquisitions/me/requests/", {
                "branch_id": self.branch_ids[branch], "purpose": purpose, "make_id": self.makes[make]["id"],
                "model_id": self.models[(make, model)]["id"], "year": year, "mileage_km": km, "fuel_type": fuel,
                "transmission": gearbox, "exterior_color": colour, "self_condition": condition,
                "accident_history": "none", "regional_spec": "gcc", "asking_price": str(asking),
                "notes": rng.choice(["السيارة بحالة جيدة، صيانة دورية في الوكالة.", "مسافر وأريد البيع بسرعة.",
                                     "أريد تبديلها بسيارة أحدث من معرضكم.", ""])}, format="json"))

    def appraise(self, request: dict, day: date, branch: str, km: int, asking: int, *, until: str = "offer") -> dict:
        visit = self.open_day(day + timedelta(days=2))
        with self.at(self.open_day(day + timedelta(days=1)), 10):
            staff = self.as_(self.manager("sales"))[0]
            self.ok(staff.post(f"/api/v1/acquisitions/requests/{request['id']}/schedule/",
                               {"at": self.moment(visit, 11).isoformat()}, format="json"))
        if until == "appointment":
            return request
        value = round_to(Decimal(asking) * Decimal(rng.choice(["0.86", "0.9", "0.93"])), 100)
        with self.at(visit, 12):
            staff = self.as_(self.manager("sales"))[0]
            self.ok(staff.post(f"/api/v1/acquisitions/requests/{request['id']}/appraise/", {
                "mileage_km": km + rng.randint(0, 300), "appraised_value": str(value),
                "findings": rng.choice(["الهيكل سليم، المحرك ممتاز، الإطارات تحتاج تبديل.",
                                        "طلاء جزئي على الباب الأمامي، الميكانيك جيد.",
                                        "حالة عامة جيدة، صيانة متأخرة للفرامل."])}, format="json"))
            if until == "appraised":
                return request
            offer = value - 300
            self.ok(staff.post(f"/api/v1/acquisitions/requests/{request['id']}/offer/", {"amount": str(offer)},
                               format="json"))
        return request

    def lead_history(self) -> None:
        """Enquiries that did not become a sale: lost leads over the months."""
        for index in range(14):
            day = self.open_day(self.start + timedelta(days=10 + index * 9))
            entry = rng.choice([e for e in self.sale_cars if e["arrived"] < day])
            name, phone = LEAD_NAMES[index % len(LEAD_NAMES)]
            with self.at(day, 15, 20):
                lead = self.ok(self.client().post("/api/v1/sales/leads/public/", {
                    "branch_id": self.branch_ids[entry["branch"]], "full_name": name, "phone": phone,
                    "message": rng.choice(LEAD_MESSAGES), "vehicle_id": entry["id"]}, format="json"))
                del lead
            with self.at(self.open_day(day + timedelta(days=2)), 11):
                agent = self.as_(self.sales_agent(entry["branch"]))[0]
                mine = self.ok(agent.get("/api/v1/sales/leads/?status=new"))
                for row in mine:
                    self.ok(agent.patch(f"/api/v1/sales/leads/{row['id']}/", {
                        "status": "lost", "lost_reason": rng.choice([
                            "اشترى من مكان آخر", "السعر أعلى من ميزانيته", "لم يرد على الاتصالات", "Wanted a newer model"])},
                        format="json"))
        self.count("lost leads", 14)

    # ---- today ----------------------------------------------------------------------------------------------
    def present(self) -> None:
        """What is open right now, consistent with today's date."""
        today = self.today
        available = [e for e in self.sale_cars if e["state"] == "available"]
        rng.shuffle(available)
        # deals in every stage
        stages = [("contract", False), ("signed", False), ("approval", True), ("draft", False), ("reserved", False),
                  ("reserved", False)]
        for stage, below in stages:
            entry = available.pop()
            start = today - timedelta(days=2) if stage != "reserved" else today - timedelta(days=1)
            start = start if start.weekday() != FRIDAY else start - timedelta(days=1)
            self.sell(entry, start, stop_at=stage, below_floor=below)
        # one more sold this week, paid in installments
        entry = available.pop()
        self.sell(entry, self.open_day(today - timedelta(days=6)), installments=True)
        # test drives coming up
        for entry in available[:5]:
            customer = self.customer_free(today)
            with self.at(today, 8, 30):
                when = self.moment(self.open_day(today + timedelta(days=rng.randint(1, 4))), rng.choice([11, 12, 15, 17]))
                if when.weekday() == 3 and when.hour >= 16:
                    when = when.replace(hour=12)
                drive = self.ok(self.as_(customer["email"])[0].post("/api/v1/sales/me/test-drives/", {
                    "vehicle_id": entry["id"], "starts_at": when.isoformat()}, format="json"))
                if rng.random() < 0.5:
                    self.ok(self.as_(self.sales_agent(entry["branch"]))[0].post(
                        f"/api/v1/sales/test-drives/{drive['id']}/move/", {"to_status": "confirmed"}, format="json"))
            customer["busy_until"] = today
            self.count("test drives coming")
        # fresh leads
        for index in range(8):
            entry = rng.choice(available)
            name, phone = LEAD_NAMES[(index + 5) % len(LEAD_NAMES)]
            with self.at(today - timedelta(days=index % 3), 9 + index, 10):
                lead = self.ok(self.client().post("/api/v1/sales/leads/public/", {
                    "branch_id": self.branch_ids[entry["branch"]], "full_name": name, "phone": phone,
                    "message": LEAD_MESSAGES[index % len(LEAD_MESSAGES)], "vehicle_id": entry["id"]}, format="json"))
                del lead  # the public form answers without the record
                if index % 3 == 1:
                    agent = self.as_(self.sales_agent(entry["branch"]))[0]
                    found = next(r for r in self.ok(agent.get("/api/v1/sales/leads/?status=new"))
                                 if r["full_name"] == name)
                    self.ok(agent.patch(
                        f"/api/v1/sales/leads/{found['id']}/", {"status": "contacted",
                                                              "notes": "اتصلت به، سيزور المعرض نهاية الأسبوع."},
                        format="json"))
            self.count("open leads")
        # rentals: out right now, and booked for the coming days
        for car_entry in self.fleet[:6]:
            pickup = self.open_day(today - timedelta(days=rng.randint(1, 3)))
            if pickup > today:
                pickup = today - timedelta(days=1)
            back = self.open_day(today + timedelta(days=rng.randint(2, 6)))
            self.rent(car_entry, pickup, back, finish=False)
            self.count("cars out now")
        for car_entry in self.fleet[6:13]:
            pickup = self.open_day(today + timedelta(days=rng.randint(1, 8)))
            back = self.open_day(pickup + timedelta(days=rng.randint(2, 7)))
            self.rent(car_entry, pickup, back, go_out=False, booked_on=today)
            self.count("upcoming rentals")
        # a rental car in the workshop
        with self.at(today - timedelta(days=1), 9):
            car_entry = self.fleet[-1]
            self.ok(self.as_(self.manager("rental"))[0].post(f"/api/v1/catalog/vehicles/{car_entry['id']}/move/", {
                "to_status": "maintenance", "reason": "صيانة دورية 60,000 كم وتبديل تيل الفرامل"}, format="json"))
        # sell requests in every stage
        stages = ["submitted", "submitted", "appointment", "appraised", "offer"]
        for index, stage in enumerate(stages):
            make, model, year, km, fuel, gearbox, colour, condition, asking = SELL_REQUESTS[7 + index]
            day = today - timedelta(days={"submitted": 0, "appointment": 1, "appraised": 4, "offer": 4}[stage])
            day = day if day.weekday() != FRIDAY else day - timedelta(days=1)
            if day.weekday() == FRIDAY - 1 and stage in ("appraised", "offer"):
                day -= timedelta(days=1)  # Thursday request: the visit would fall on Saturday, still in the past
            customer = self.customer_free(today, verified=False)
            branch = rng.choice(["damascus", "aleppo", "latakia"])
            request = self.sell_request(customer, day if stage != "submitted" else today, branch, make, model, year,
                                        km, fuel, gearbox, colour, condition, asking,
                                        purpose="trade_in" if index == 1 else "sell")
            if stage != "submitted":
                if stage == "appointment":
                    with self.at(today, 8, 45):
                        self.ok(self.as_(self.manager("sales"))[0].post(
                            f"/api/v1/acquisitions/requests/{request['id']}/schedule/",
                            {"at": self.moment(self.open_day(today + timedelta(days=2)), 11).isoformat()},
                            format="json"))
                else:
                    self.appraise(request, day, branch, km, asking,
                                  until="appraised" if stage == "appraised" else "offer")
            self.count("open sell requests")
        # a car on its way between branches, and fresh arrivals waiting for the Doctor Check
        with self.at(today - timedelta(days=1), 10):
            moving = next(e for e in available[6:] if e["branch"] == "aleppo")
            self.ok(self.as_(self.manager("sales"))[0].post("/api/v1/catalog/transfers/", {
                "vehicle_id": moving["id"], "to_branch_id": self.branch_ids["damascus"],
                "note": "طلب زبون في دمشق لتجربة السيارة"}, format="json"))
            moving["state"] = "in_transit"
        self.count("cars in transit")
        self.promotions()
        self.home_page()

    def promotions(self) -> None:
        today = self.today
        with self.at(today - timedelta(days=20), 9):
            manager = self.as_(self.manager("sales"))[0]
            window = {"starts_at": self.moment(today - timedelta(days=20), 0).isoformat(),
                      "ends_at": self.moment(today + timedelta(days=40), 23).isoformat()}
            self.hybrid = self.ok(manager.post("/api/v1/promotions/campaigns/", {
                "name_ar": "شهر الهايبرد", "name_en": "Hybrid month", **window,
                "description_ar": "خصم 3% على كل سيارات الهايبرد حتى 1000 دولار.",
                "description_en": "3% off every hybrid, up to $1,000.",
                "rules": [{"applies_to": "sale", "kind": "percent", "value": "3", "fuel_type": "hybrid",
                           "max_discount": "1000"}]}, format="json"))
            self.electric = self.ok(manager.post("/api/v1/promotions/campaigns/", {
                "name_ar": "انطلق كهربائياً", "name_en": "Go electric", **window,
                "description_ar": "1,500 دولار خصم على السيارات الكهربائية مع شاحن منزلي هدية.",
                "description_en": "$1,500 off electric cars, home charger included.",
                "rules": [{"applies_to": "sale", "kind": "fixed", "value": "1500", "fuel_type": "electric"}]},
                format="json"))
            self.ok(manager.post("/api/v1/promotions/coupons/", {
                "code": "WELCOME2026", "description": "هدية ترحيب للزبائن الجدد", "applies_to": "sale",
                "kind": "fixed", "value": "250", "per_customer_limit": 1, **window}, format="json"))
            self.ok(manager.post("/api/v1/promotions/coupons/batch/", {
                "description": "شركاء — نقابة المهندسين", "applies_to": "sale", "kind": "percent", "value": "5",
                "max_discount": "750", "count": 20, "prefix": "ENG", **window}, format="json"))
            rental = self.as_(self.manager("rental"))[0]
            self.winter = self.ok(rental.post("/api/v1/promotions/campaigns/", {
                "name_ar": "أسبوع الشتاء", "name_en": "Winter week", **window,
                "description_ar": "استأجر 7 أيام أو أكثر ووفّر 15%.", "description_en": "Rent 7 days or more, save 15%.",
                "rules": [{"applies_to": "rental", "kind": "percent", "value": "15", "min_rental_days": 7}]},
                format="json"))
            self.ok(rental.post("/api/v1/promotions/coupons/", {
                "code": "RENT10", "description": "خصم 10% على الإيجار", "applies_to": "rental", "kind": "percent",
                "value": "10", "max_redemptions": 200, "per_customer_limit": 2, **window}, format="json"))
            year_end = date(today.year, 12, 20) if today.month == 12 or today.month < 12 else date(today.year + 1, 12, 20)
            if year_end <= today:
                year_end = today + timedelta(days=10)
            self.ok(rental.post("/api/v1/rentals/manage/seasons/", {
                "name_ar": "عطلة الأعياد", "name_en": "Holiday season", "starts_on": str(year_end),
                "ends_on": str(year_end + timedelta(days=16)), "percent": "20"}, format="json"))
            for spec in SALE_CARS[:6]:
                try:
                    self.ok(manager.post("/api/v1/acquisitions/valuation-bases/", {
                        "make_id": self.makes[spec["make"]]["id"],
                        "model_id": self.models[(spec["make"], spec["model"])]["id"], "year": spec["year"],
                        "retail_value": str(spec["price"])}, format="json"))
                except SystemExit:
                    pass

    def home_page(self) -> None:
        live = {e["spec"]["model"]: e for e in self.sale_cars if e["state"] == "available"}
        pick = lambda *models: next((live[m] for m in models if m in live), None)  # noqa: E731
        slots = []
        lc = pick("land-cruiser", "lx", "patrol")
        if lc:
            slots.append({"kind": "vehicle", "vehicle_id": lc["id"], "badge_ar": "الأكثر طلباً", "badge_en": "Most wanted",
                          "subtitle_ar": "فحص دكتور ٩١ نقطة وضمان على المحرك", "subtitle_en": "91-point Doctor Check, engine warranty",
                          "cta": "test_drive"})
        ev = pick("ioniq-5", "ev6", "atto-3", "model-3")
        if ev:
            slots.append({"kind": "vehicle", "vehicle_id": ev["id"], "campaign_id": self.electric["id"],
                          "badge_ar": "كهربائية", "badge_en": "Electric"})
        hy = pick("rav4", "corolla", "tucson")
        if hy:
            slots.append({"kind": "vehicle", "vehicle_id": hy["id"], "campaign_id": self.hybrid["id"],
                          "badge_ar": "عرض الهايبرد", "badge_en": "Hybrid offer"})
        lux = pick("c-class", "e-class", "glc", "x5", "es")
        if lux:
            slots.append({"kind": "vehicle", "vehicle_id": lux["id"], "badge_ar": "فخامة", "badge_en": "Luxury"})
        fam = pick("santa-fe", "sorento", "sportage", "camry")
        if fam:
            slots.append({"kind": "vehicle", "vehicle_id": fam["id"], "badge_ar": "للعائلة", "badge_en": "Family pick"})
        slots.append({"kind": "campaign", "campaign_id": self.winter["id"], "cta": "rent",
                      "headline_ar": "استأجر أسبوعاً ووفّر ١٥٪", "headline_en": "Rent for a week, save 15%",
                      "badge_ar": "إيجار", "badge_en": "Rental"})
        with self.at(self.today, 8):
            manager = self.as_(self.manager("sales"))[0]
            for position, slot in enumerate(slots[:6], start=1):
                self.ok(manager.put(f"/api/v1/storefront/manage/slots/{position}/", slot, format="json"))
            rental_photo = PHOTOS / "toyota-rav4-xa50" / "01.jpg"
            self.ok(manager.put(f"/api/v1/storefront/manage/slots/{len(slots[:6])}/image/",
                                {"image": upload(rental_photo)}, format="multipart"))

    def report(self) -> None:
        print("Realistic data ready:")
        for what, n in self.counts.items():
            print(f"  {n:>4}  {what}")
        print(f"  password for every account: {DEMO_PASSWORD}")
        print(f"  staff: {ADMIN_EMAIL} and " + ", ".join(sorted({e for es in self.staff_email.values() for e in es})))
        print(f"  customers: sami@{DOMAIN}, lina@{DOMAIN} and {len(self.customers) - 2} more (same password)")


# ---- helpers ------------------------------------------------------------------------------------------------
FUEL_PRICES = {"petrol": "1.100", "diesel": "0.950", "electricity": "0.200", "lpg": "0.700", "cng": "0.600"}
TANKS = {"hatchback": "35", "sedan": "50", "crossover": "50", "suv": "60", "pickup": "80"}


def driving_terms(spec: dict) -> dict:
    """Realistic tank sizes; the big 4x4s go out on a prepaid tank, the long-distance cars with unlimited km."""
    tank = "70" if spec["seats"] >= 7 else TANKS.get(spec["body_type"], "50")
    return {"tank_capacity": tank,
            "fuel_policy": "prepaid" if spec["drivetrain"] == "4wd" else "full_to_full",
            "unlimited_km": spec["model"] in ("camry", "santa-fe")}


def round_to(value: Decimal, step: int) -> Decimal:
    return (value / step).quantize(Decimal("1")) * step


ENGINE_CC = {"camry": 2500, "land-cruiser": 4600, "c-class": 2000, "sportage": 2000, "tucson": 2000, "lancer": 1600,
             "civic": 1500, "cruze": 1800, "corolla": 1600, "elantra": 1600, "cerato": 1600, "sunny": 1500}


VIN_CHARS = "ABCDEFGHJKLMNPRSTUVWXYZ0123456789"
WMI = {"toyota": "JTD", "hyundai": "KMH", "kia": "KNA", "nissan": "JN1", "mitsubishi": "JMB", "mercedes-benz": "WDD",
       "bmw": "WBA", "volkswagen": "WVW", "honda": "JHM", "mazda": "JM1", "lexus": "JTH", "chery": "LVV",
       "geely": "L6T", "byd": "LGX", "mg": "LSJ", "tesla": "5YJ", "land-rover": "SAL", "jeep": "1C4", "ford": "1FA",
       "peugeot": "VF3", "renault": "VF1", "suzuki": "JS2", "skoda": "TMB", "chevrolet": "1GN"}


def vin_from(make: str, serial: int) -> str:
    body = "".join(rng.choice(VIN_CHARS) for _ in range(8))
    return f"{WMI.get(make, 'XXX')}{body}{serial:06d}"[:17]


def vin_for(spec: dict, serial: int) -> str:
    return vin_from(spec["make"], 100 + serial)


def plate(branch: str) -> str:
    city = {"damascus": "دمشق", "damascus-kafarsouseh": "دمشق", "aleppo": "حلب", "homs": "حمص", "latakia": "اللاذقية",
            "tartus": "طرطوس"}[branch]
    return f"{city} {rng.randint(100000, 999999)}"


def upload(path: Path):
    from django.core.files.uploadedfile import SimpleUploadedFile

    return SimpleUploadedFile(path.name, path.read_bytes(), content_type="image/jpeg")


def license_scan(name: str):
    """A plain stand-in for a scanned licence (no real document is used)."""
    from django.core.files.uploadedfile import SimpleUploadedFile
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (856, 540), (226, 232, 240))
    draw = ImageDraw.Draw(image)
    draw.rectangle((24, 24, 832, 516), outline=(90, 100, 120), width=4)
    draw.rectangle((48, 120, 248, 380), fill=(180, 188, 200))
    draw.text((280, 130), "DRIVING LICENCE - DEMO", fill=(30, 40, 60))
    draw.text((280, 180), "SPECIMEN - NOT A REAL DOCUMENT", fill=(150, 30, 30))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=80)
    return SimpleUploadedFile("licence.jpg", buffer.getvalue(), content_type="image/jpeg")


if __name__ == "__main__":
    main()
