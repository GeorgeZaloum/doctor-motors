"""Makes, models and features common on the Syrian and regional market. Safe to run again (idempotent)."""
from django.core.management.base import BaseCommand
from django.db import transaction

from ...models import CarModel, Feature, Make

MAKES = {
    # slug: (Arabic, English, country, [(model slug, Arabic, English, body type)])
    "toyota": ("تويوتا", "Toyota", "Japan", [("corolla", "كورولا", "Corolla", "sedan"), ("camry", "كامري", "Camry", "sedan"),
               ("rav4", "راف فور", "RAV4", "suv"), ("land-cruiser", "لاند كروزر", "Land Cruiser", "suv"),
               ("hilux", "هايلكس", "Hilux", "pickup"), ("yaris", "يارس", "Yaris", "hatchback"),
               ("prado", "برادو", "Prado", "suv")]),
    "hyundai": ("هيونداي", "Hyundai", "South Korea", [("elantra", "إلنترا", "Elantra", "sedan"),
                ("accent", "أكسنت", "Accent", "sedan"), ("tucson", "توسان", "Tucson", "suv"),
                ("santa-fe", "سانتافي", "Santa Fe", "suv"), ("sonata", "سوناتا", "Sonata", "sedan"),
                ("ioniq-5", "أيونيك 5", "IONIQ 5", "crossover")]),
    "kia": ("كيا", "Kia", "South Korea", [("rio", "ريو", "Rio", "sedan"), ("cerato", "سيراتو", "Cerato", "sedan"),
            ("sportage", "سبورتاج", "Sportage", "suv"), ("sorento", "سورينتو", "Sorento", "suv"),
            ("picanto", "بيكانتو", "Picanto", "hatchback"), ("ev6", "إي في 6", "EV6", "crossover")]),
    "nissan": ("نيسان", "Nissan", "Japan", [("sunny", "صني", "Sunny", "sedan"), ("altima", "ألتيما", "Altima", "sedan"),
               ("x-trail", "إكس تريل", "X-Trail", "suv"), ("patrol", "باترول", "Patrol", "suv"),
               ("navara", "نافارا", "Navara", "pickup")]),
    "mitsubishi": ("ميتسوبيشي", "Mitsubishi", "Japan", [("lancer", "لانسر", "Lancer", "sedan"),
                   ("pajero", "باجيرو", "Pajero", "suv"), ("outlander", "آوتلاندر", "Outlander", "suv"),
                   ("l200", "إل 200", "L200", "pickup")]),
    "mercedes-benz": ("مرسيدس بنز", "Mercedes-Benz", "Germany", [("c-class", "الفئة C", "C-Class", "sedan"),
                      ("e-class", "الفئة E", "E-Class", "sedan"), ("s-class", "الفئة S", "S-Class", "sedan"),
                      ("glc", "جي إل سي", "GLC", "suv"), ("g-class", "الفئة G", "G-Class", "suv")]),
    "bmw": ("بي إم دبليو", "BMW", "Germany", [("3-series", "الفئة الثالثة", "3 Series", "sedan"),
            ("5-series", "الفئة الخامسة", "5 Series", "sedan"), ("x5", "إكس 5", "X5", "suv"),
            ("x3", "إكس 3", "X3", "suv"), ("i4", "آي 4", "i4", "sedan")]),
    "volkswagen": ("فولكس فاجن", "Volkswagen", "Germany", [("golf", "غولف", "Golf", "hatchback"),
                   ("passat", "باسات", "Passat", "sedan"), ("tiguan", "تيغوان", "Tiguan", "suv"),
                   ("id4", "آي دي 4", "ID.4", "crossover")]),
    "chevrolet": ("شيفروليه", "Chevrolet", "USA", [("cruze", "كروز", "Cruze", "sedan"), ("malibu", "ماليبو", "Malibu", "sedan"),
                  ("tahoe", "تاهو", "Tahoe", "suv"), ("silverado", "سيلفرادو", "Silverado", "pickup")]),
    "ford": ("فورد", "Ford", "USA", [("focus", "فوكس", "Focus", "hatchback"), ("explorer", "إكسبلورر", "Explorer", "suv"),
             ("ranger", "رينجر", "Ranger", "pickup"), ("mustang", "موستانج", "Mustang", "coupe")]),
    "peugeot": ("بيجو", "Peugeot", "France", [("208", "208", "208", "hatchback"), ("301", "301", "301", "sedan"),
                ("3008", "3008", "3008", "suv"), ("partner", "بارتنر", "Partner", "van")]),
    "renault": ("رينو", "Renault", "France", [("logan", "لوغان", "Logan", "sedan"), ("duster", "داستر", "Duster", "suv"),
                ("megane", "ميغان", "Megane", "hatchback")]),
    "suzuki": ("سوزوكي", "Suzuki", "Japan", [("swift", "سويفت", "Swift", "hatchback"), ("vitara", "فيتارا", "Vitara", "suv"),
               ("jimny", "جيمني", "Jimny", "suv")]),
    "honda": ("هوندا", "Honda", "Japan", [("civic", "سيفيك", "Civic", "sedan"), ("accord", "أكورد", "Accord", "sedan"),
              ("cr-v", "سي آر في", "CR-V", "suv")]),
    "mazda": ("مازدا", "Mazda", "Japan", [("mazda3", "مازدا 3", "Mazda3", "sedan"), ("cx-5", "سي إكس 5", "CX-5", "suv")]),
    "lexus": ("لكزس", "Lexus", "Japan", [("es", "إي إس", "ES", "sedan"), ("rx", "آر إكس", "RX", "suv"),
              ("lx", "إل إكس", "LX", "suv")]),
    "chery": ("شيري", "Chery", "China", [("tiggo-7", "تيغو 7", "Tiggo 7", "suv"), ("arrizo-5", "أريزو 5", "Arrizo 5", "sedan")]),
    "geely": ("جيلي", "Geely", "China", [("emgrand", "إمغراند", "Emgrand", "sedan"), ("coolray", "كولراي", "Coolray", "crossover")]),
    "byd": ("بي واي دي", "BYD", "China", [("atto-3", "أتو 3", "Atto 3", "crossover"), ("seal", "سيل", "Seal", "sedan"),
            ("han", "هان", "Han", "sedan")]),
    "mg": ("إم جي", "MG", "China", [("mg5", "إم جي 5", "MG5", "sedan"), ("zs", "زد إس", "ZS", "suv"),
           ("mg4", "إم جي 4", "MG4 Electric", "hatchback")]),
    "tesla": ("تسلا", "Tesla", "USA", [("model-3", "موديل 3", "Model 3", "sedan"), ("model-y", "موديل Y", "Model Y", "crossover")]),
    "land-rover": ("لاند روفر", "Land Rover", "United Kingdom", [("range-rover", "رينج روفر", "Range Rover", "suv"),
                   ("defender", "ديفندر", "Defender", "suv")]),
    "jeep": ("جيب", "Jeep", "USA", [("wrangler", "رانجلر", "Wrangler", "suv"), ("grand-cherokee", "غراند شيروكي", "Grand Cherokee", "suv")]),
    "skoda": ("سكودا", "Skoda", "Czech Republic", [("octavia", "أوكتافيا", "Octavia", "sedan")]),
    "opel": ("أوبل", "Opel", "Germany", [("astra", "أسترا", "Astra", "hatchback"), ("corsa", "كورسا", "Corsa", "hatchback")]),
    "saipa": ("سايبا", "Saipa", "Iran", [("pride", "برايد", "Pride", "sedan"), ("shahin", "شاهين", "Shahin", "sedan")]),
}

FEATURES = [
    # code, Arabic, English, category
    ("abs", "مكابح مانعة للانغلاق ABS", "ABS brakes", "safety"),
    ("esp", "نظام الثبات الإلكتروني ESP", "Stability control (ESP)", "safety"),
    ("airbags_front", "وسائد هوائية أمامية", "Front airbags", "safety"),
    ("airbags_side", "وسائد هوائية جانبية وستائرية", "Side and curtain airbags", "safety"),
    ("lane_assist", "مساعد البقاء في المسار", "Lane keeping assist", "safety"),
    ("blind_spot", "مراقبة النقطة العمياء", "Blind-spot monitoring", "safety"),
    ("adaptive_cruise", "مثبت سرعة تكيّفي", "Adaptive cruise control", "safety"),
    ("auto_emergency_brake", "مكابح طوارئ ذاتية", "Automatic emergency braking", "safety"),
    ("isofix", "نقاط تثبيت مقاعد الأطفال ISOFIX", "ISOFIX child seat mounts", "safety"),
    ("tpms", "حساسات ضغط الإطارات", "Tyre pressure monitoring", "safety"),
    ("rear_camera", "كاميرا خلفية", "Rear-view camera", "technology"),
    ("camera_360", "كاميرا 360 درجة", "360° camera", "technology"),
    ("parking_sensors", "حساسات ركن", "Parking sensors", "technology"),
    ("self_parking", "ركن ذاتي", "Self-parking", "technology"),
    ("keyless_entry", "دخول بدون مفتاح", "Keyless entry", "technology"),
    ("push_start", "تشغيل بالزر", "Push-button start", "technology"),
    ("head_up_display", "شاشة عرض على الزجاج", "Head-up display", "technology"),
    ("digital_cluster", "عدادات رقمية", "Digital instrument cluster", "technology"),
    ("wireless_charging", "شاحن لاسلكي", "Wireless phone charging", "technology"),
    ("touchscreen", "شاشة لمس", "Touchscreen", "multimedia"),
    ("navigation", "نظام ملاحة", "Navigation", "multimedia"),
    ("apple_carplay", "Apple CarPlay", "Apple CarPlay", "multimedia"),
    ("android_auto", "Android Auto", "Android Auto", "multimedia"),
    ("bluetooth", "بلوتوث", "Bluetooth", "multimedia"),
    ("premium_audio", "نظام صوت فاخر", "Premium audio", "multimedia"),
    ("usb_ports", "منافذ USB", "USB ports", "multimedia"),
    ("climate_control", "تكييف أوتوماتيكي", "Automatic climate control", "comfort"),
    ("dual_zone_ac", "تكييف بمنطقتين", "Dual-zone climate", "comfort"),
    ("rear_ac", "تكييف خلفي", "Rear air conditioning", "comfort"),
    ("heated_seats", "مقاعد مدفأة", "Heated seats", "comfort"),
    ("ventilated_seats", "مقاعد مبرّدة", "Ventilated seats", "comfort"),
    ("power_seats", "مقاعد كهربائية", "Power seats", "comfort"),
    ("memory_seats", "ذاكرة للمقاعد", "Memory seats", "comfort"),
    ("electric_tailgate", "صندوق خلفي كهربائي", "Power tailgate", "comfort"),
    ("cruise_control", "مثبت سرعة", "Cruise control", "comfort"),
    ("sunroof", "فتحة سقف", "Sunroof", "exterior"),
    ("panoramic_roof", "سقف بانورامي", "Panoramic roof", "exterior"),
    ("led_headlights", "مصابيح LED", "LED headlights", "exterior"),
    ("alloy_wheels", "جنوط ألمنيوم", "Alloy wheels", "exterior"),
    ("roof_rails", "حامل سقف", "Roof rails", "exterior"),
    ("tow_hitch", "شنكل سحب", "Tow hitch", "exterior"),
    ("leather_seats", "مقاعد جلد", "Leather seats", "interior"),
    ("third_row", "صف ثالث من المقاعد", "Third seat row", "interior"),
    ("ambient_lighting", "إضاءة داخلية محيطة", "Ambient lighting", "interior"),
    ("sport_mode", "وضع القيادة الرياضي", "Sport driving mode", "performance"),
    ("paddle_shifters", "مبدلات سرعة خلف المقود", "Paddle shifters", "performance"),
    ("turbo", "محرك تيربو", "Turbocharged engine", "performance"),
    ("off_road_mode", "أوضاع الطرق الوعرة", "Off-road modes", "performance"),
    ("diff_lock", "قفل الدفرنس", "Differential lock", "performance"),
]


class Command(BaseCommand):
    help = "Seed makes, models and features (idempotent)."

    @transaction.atomic
    def handle(self, *args, **options):
        for slug, (name_ar, name_en, country, models) in MAKES.items():
            make, _ = Make.objects.update_or_create(slug=slug, defaults={"name_ar": name_ar, "name_en": name_en,
                                                                         "country": country})
            for model_slug, model_ar, model_en, body in models:
                CarModel.objects.update_or_create(make=make, slug=model_slug, defaults={
                    "name_ar": model_ar, "name_en": model_en, "body_type": body})
        for code, name_ar, name_en, category in FEATURES:
            Feature.objects.update_or_create(code=code, defaults={"name_ar": name_ar, "name_en": name_en,
                                                                  "category": category})
        self.stdout.write(f"{Make.objects.count()} makes, {CarModel.objects.count()} models, "
                          f"{Feature.objects.count()} features")
