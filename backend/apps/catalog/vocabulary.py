"""The vocabulary of a car listing, in English and Arabic. The web app builds the "add a car" form from
`GET /api/v1/catalog/options/`, so a new option added here appears in the form without frontend work."""
from django.db import models

# (value, English, Arabic)
BODY_TYPES = [
    ("sedan", "Sedan", "سيدان"), ("hatchback", "Hatchback", "هاتشباك"), ("suv", "SUV", "دفع رباعي SUV"),
    ("crossover", "Crossover", "كروس أوفر"), ("coupe", "Coupe", "كوبيه"), ("convertible", "Convertible", "مكشوفة"),
    ("wagon", "Station wagon", "ستيشن"), ("pickup", "Pickup", "بيك أب"), ("van", "Van", "فان"),
    ("minivan", "Minivan", "ميني فان"), ("truck", "Truck", "شاحنة"), ("bus", "Minibus", "ميكرو باص"),
]
FUEL_TYPES = [
    ("petrol", "Petrol", "بنزين"), ("diesel", "Diesel", "ديزل (مازوت)"), ("hybrid", "Hybrid", "هايبرد"),
    ("mild_hybrid", "Mild hybrid", "هايبرد خفيف"), ("plug_in_hybrid", "Plug-in hybrid", "هايبرد قابل للشحن"),
    ("electric", "Electric", "كهرباء"), ("lpg", "LPG (gas)", "غاز LPG"), ("cng", "CNG", "غاز طبيعي CNG"),
    ("hydrogen", "Hydrogen", "هيدروجين"),
]
TRANSMISSIONS = [
    ("manual", "Manual", "عادي (يدوي)"), ("automatic", "Automatic", "أوتوماتيك"), ("cvt", "CVT", "CVT متغير"),
    ("dct", "Dual-clutch (DCT)", "دبل كلتش DCT"), ("amt", "Automated manual (AMT)", "يدوي مؤتمت AMT"),
    ("single_speed", "Single-speed (EV)", "سرعة واحدة (كهربائية)"),
]
DRIVETRAINS = [
    ("fwd", "Front-wheel drive", "دفع أمامي"), ("rwd", "Rear-wheel drive", "دفع خلفي"),
    ("awd", "All-wheel drive", "دفع كلي AWD"), ("4wd", "Four-wheel drive (4x4)", "دفع رباعي 4x4"),
]
CONDITIONS = [
    ("new", "New", "جديدة"), ("used", "Used", "مستعملة"),
    ("certified", "Doctor-certified used", "مستعملة معتمدة من الدكتور"),
]
REGIONAL_SPECS = [
    ("gcc", "GCC specs", "مواصفات خليجية"), ("american", "American specs", "مواصفات أمريكية"),
    ("european", "European specs", "مواصفات أوروبية"), ("korean", "Korean specs", "مواصفات كورية"),
    ("japanese", "Japanese specs", "مواصفات يابانية"), ("chinese", "Chinese specs", "مواصفات صينية"),
    ("local", "Local market", "سوق محلي"), ("other", "Other", "أخرى"),
]
INTERIOR_MATERIALS = [
    ("fabric", "Fabric", "قماش"), ("leather", "Leather", "جلد"), ("leatherette", "Leatherette", "جلد صناعي"),
    ("alcantara", "Alcantara", "ألكانتارا"), ("mixed", "Mixed", "مختلط"),
]
ACCIDENT_HISTORY = [
    ("none", "No accidents", "بدون حوادث"), ("minor", "Minor (cosmetic)", "حادث بسيط (تجميلي)"),
    ("moderate", "Moderate (repaired)", "حادث متوسط (مُصلح)"), ("major", "Major (structural)", "حادث كبير (هيكلي)"),
]
PAINT_CONDITION = [
    ("original", "Original paint", "دهان وكالة"), ("partly_repainted", "Partly repainted", "دهان جزئي"),
    ("fully_repainted", "Fully repainted", "دهان كامل"),
]
USAGES = [("sale", "For sale", "للبيع"), ("rental", "Rental fleet", "أسطول الإيجار")]
STATUSES = [
    ("draft", "Draft", "مسودة"), ("available", "Available", "متاحة"), ("reserved", "Reserved", "محجوزة"),
    ("sold", "Sold", "مباعة"), ("rented", "Rented out", "مؤجرة"), ("maintenance", "In maintenance", "في الصيانة"),
    ("in_transit", "Moving between branches", "قيد النقل بين الفروع"), ("retired", "Retired", "خارج الخدمة"),
]
SOURCES = [
    ("dealer_import", "Imported by the company", "استيراد الشركة"),
    ("bought_from_customer", "Bought from a customer", "شراء من عميل"),
    ("trade_in", "Trade-in", "استبدال (Trade-in)"), ("auction", "Auction", "مزاد"), ("other", "Other", "أخرى"),
]
FEATURE_CATEGORIES = [
    ("safety", "Safety", "الأمان"), ("comfort", "Comfort", "الراحة"), ("technology", "Technology", "التقنية"),
    ("multimedia", "Multimedia", "الوسائط"), ("exterior", "Exterior", "الخارجية"), ("interior", "Interior", "الداخلية"),
    ("performance", "Performance", "الأداء"),
]

SOURCE_CHOICES = [(value, english) for value, english, _arabic in SOURCES]  # named for the API schema

COMBUSTION = {"petrol", "diesel", "lpg", "cng"}
ELECTRIFIED = {"hybrid", "mild_hybrid", "plug_in_hybrid", "electric", "hydrogen"}
NEEDS_BATTERY = {"plug_in_hybrid", "electric"}


def choices(vocabulary) -> list[tuple[str, str]]:
    return [(value, english) for value, english, _arabic in vocabulary]


def labelled(vocabulary) -> list[dict]:
    return [{"value": value, "en": english, "ar": arabic} for value, english, arabic in vocabulary]


class VehicleStatus(models.TextChoices):
    DRAFT = "draft"
    AVAILABLE = "available"
    RESERVED = "reserved"
    SOLD = "sold"
    RENTED = "rented"
    MAINTENANCE = "maintenance"
    IN_TRANSIT = "in_transit"
    RETIRED = "retired"


class Usage(models.TextChoices):
    SALE = "sale"
    RENTAL = "rental"


OPTIONS = {
    "body_types": BODY_TYPES, "fuel_types": FUEL_TYPES, "transmissions": TRANSMISSIONS, "drivetrains": DRIVETRAINS,
    "conditions": CONDITIONS, "regional_specs": REGIONAL_SPECS, "interior_materials": INTERIOR_MATERIALS,
    "accident_history": ACCIDENT_HISTORY, "paint_condition": PAINT_CONDITION, "usages": USAGES,
    "statuses": STATUSES, "sources": SOURCES, "feature_categories": FEATURE_CATEGORIES,
}
