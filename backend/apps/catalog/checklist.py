"""The Doctor Check: Doctor Motors' inspection checklist, scoring and grades.

Every item is answered pass / attention / fail (or n/a when it does not apply, e.g. a gearbox check on an
electric car). The score is the weighted share of points per category. A failed *critical* item (structure,
brakes, airbags, flood or fire damage, steering) caps the score below the certification line, whatever
the rest says: a beautiful car with a bent chassis is not a good car.
"""
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal


@dataclass(frozen=True)
class Item:
    code: str
    en: str
    ar: str
    critical: bool = False


@dataclass(frozen=True)
class Category:
    code: str
    en: str
    ar: str
    weight: int
    items: tuple[Item, ...]


def _items(*rows) -> tuple[Item, ...]:
    return tuple(Item(*row) for row in rows)


CATEGORIES: tuple[Category, ...] = (
    Category("structure", "Body & structure", "الهيكل والبودي", 18, _items(
        ("chassis_frame", "Chassis / frame straight, no welds", "الشاصي مستقيم بلا لحام", True),
        ("pillars", "A/B/C pillars undamaged", "الأعمدة A/B/C سليمة", True),
        ("aprons", "Front aprons and rails", "الدعامات الأمامية", True),
        ("rear_panel", "Rear panel and boot floor", "اللوح الخلفي وأرضية الصندوق", False),
        ("flood_signs", "No flood signs (rust lines, silt, smell)", "لا آثار غرق (صدأ، طمي، رائحة)", True),
        ("fire_signs", "No fire damage", "لا آثار حريق", True),
        ("panel_gaps", "Even panel gaps", "تناسق الفراغات بين القطع", False),
        ("paint_thickness", "Paint thickness within factory range", "سماكة الدهان ضمن مجال الوكالة", False),
        ("dents_scratches", "Dents and scratches", "الطعجات والخدوش", False),
        ("rust", "Body rust", "صدأ البودي", False),
        ("bumpers", "Bumpers and mounts", "الصدامات وتثبيتها", False),
        ("doors_hinges", "Doors, hinges and seals", "الأبواب والمفصلات والجلود", False),
        ("bonnet_boot", "Bonnet and boot lids, struts", "غطاء المحرك والصندوق والمساعدات", False),
        ("roof_sunroof", "Roof and sunroof", "السقف وفتحة السقف", False),
    )),
    Category("glass_lights", "Glass & lights", "الزجاج والإضاءة", 5, _items(
        ("windscreen", "Windscreen chips and cracks", "الزجاج الأمامي (كسور وتشققات)", False),
        ("windows", "Side and rear glass", "الزجاج الجانبي والخلفي", False),
        ("mirrors", "Mirrors, folding and heating", "المرايا (طي وتدفئة)", False),
        ("headlights", "Headlights, low and high beam", "المصابيح الأمامية (عادي وعالي)", False),
        ("tail_lights", "Tail and brake lights", "المصابيح الخلفية والفرامل", False),
        ("indicators", "Indicators and hazard lights", "الإشارات والطوارئ", False),
        ("fog_lights", "Fog lights", "مصابيح الضباب", False),
        ("plate_light", "Number plate light", "إضاءة اللوحة", False),
    )),
    Category("engine", "Engine & powertrain", "المحرك ومجموعة الدفع", 16, _items(
        ("cold_start", "Cold start, idle smooth", "الإقلاع البارد وثبات الدوران", False),
        ("engine_noise", "No abnormal engine noise", "لا أصوات غير طبيعية", False),
        ("oil_leaks", "No oil leaks", "لا تسريب زيت", False),
        ("coolant", "Coolant level and condition", "مستوى وحالة سائل التبريد", False),
        ("oil_condition", "Engine oil level and condition", "مستوى وحالة زيت المحرك", False),
        ("belts_hoses", "Belts and hoses", "السيور والخراطيم", False),
        ("exhaust_smoke", "No abnormal exhaust smoke", "لا دخان غير طبيعي", False),
        ("exhaust_system", "Exhaust system and mounts", "نظام العادم وتثبيته", False),
        ("turbo", "Turbocharger (if fitted)", "التيربو (إن وجد)", False),
        ("engine_mounts", "Engine mounts", "قواعد المحرك", False),
        ("fuel_system", "Fuel system, no leaks", "نظام الوقود بلا تسريب", True),
        ("radiator", "Radiator and fan", "الرادياتير والمروحة", False),
        ("diagnostic_codes", "No stored fault codes (OBD scan)", "لا أعطال مخزنة (فحص كمبيوتر)", False),
    )),
    Category("transmission", "Transmission & drivetrain", "ناقل الحركة والدفع", 10, _items(
        ("shift_quality", "Smooth gear changes", "نعومة تبديل السرعات", False),
        ("clutch", "Clutch bite and slip (manual)", "الدبرياج (يدوي)", False),
        ("gearbox_noise", "No gearbox noise", "لا أصوات من علبة السرعة", False),
        ("gearbox_leaks", "No gearbox leaks", "لا تسريب من علبة السرعة", False),
        ("transfer_case", "Transfer case / 4x4 engages", "علبة التحويل / الدفع الرباعي", False),
        ("driveshafts", "Driveshafts and CV joints", "أعمدة الدوران والصليبات", False),
        ("differential", "Differential", "الدفرنس", False),
    )),
    Category("ev_hybrid", "Battery & electric drive", "البطارية والدفع الكهربائي", 10, _items(
        ("hv_battery_health", "High-voltage battery health (SoH)", "صحة بطارية الجهد العالي", True),
        ("charging_port", "Charging port and cable", "منفذ الشحن والكابل", False),
        ("charging_ac_dc", "AC and DC charging work", "الشحن العادي والسريع يعملان", False),
        ("electric_motor", "Electric motor, no noise", "المحرك الكهربائي بلا أصوات", False),
        ("thermal_system", "Battery cooling system", "نظام تبريد البطارية", False),
        ("regen_braking", "Regenerative braking", "الكبح المتجدد", False),
    )),
    Category("brakes", "Brakes", "الفرامل", 10, _items(
        ("brake_pads", "Pad thickness", "سماكة الفحمات", True),
        ("brake_discs", "Discs and drums", "الأقراص والطبول", True),
        ("brake_fluid", "Brake fluid", "زيت الفرامل", False),
        ("brake_lines", "Brake lines, no leaks", "أنابيب الفرامل بلا تسريب", True),
        ("handbrake", "Parking brake holds", "فرامل اليد", False),
        ("abs", "ABS / ESP warning lights off", "مؤشرات ABS / ESP مطفأة", True),
    )),
    Category("suspension_steering", "Suspension & steering", "التعليق والتوجيه", 8, _items(
        ("shock_absorbers", "Shock absorbers", "المساعدات", False),
        ("springs", "Springs", "النوابض", False),
        ("control_arms", "Control arms and bushes", "المقصات والجلب", False),
        ("ball_joints", "Ball joints and tie rods", "الكبالات وأذرع التوجيه", True),
        ("steering_play", "No steering play", "لا فراغ في المقود", True),
        ("power_steering", "Power steering", "التوجيه المعزز", False),
        ("alignment", "Wheel alignment (car tracks straight)", "ميزانية الإطارات (السير المستقيم)", False),
    )),
    Category("tyres_wheels", "Tyres & wheels", "الإطارات والجنوط", 5, _items(
        ("tread_depth", "Tread depth (all four)", "عمق النقشة (الأربعة)", False),
        ("tyre_age", "Tyre age (DOT date)", "عمر الإطارات (تاريخ الإنتاج)", False),
        ("uneven_wear", "No uneven wear", "لا اهتراء غير متساوٍ", False),
        ("rims", "Rims, no cracks or bends", "الجنوط بلا كسور أو اعوجاج", False),
        ("spare_tyre", "Spare tyre and tools", "الإطار الاحتياطي والعدة", False),
    )),
    Category("electrical", "Electrical & electronics", "الكهرباء والإلكترونيات", 6, _items(
        ("battery_12v", "12 V battery health", "صحة البطارية 12 فولت", False),
        ("alternator", "Charging system", "نظام الشحن (الدينامو)", False),
        ("dashboard_warnings", "No dashboard warnings", "لا تحذيرات على العدادات", False),
        ("power_windows", "Power windows and locks", "النوافذ والأقفال الكهربائية", False),
        ("infotainment", "Screen, radio, Bluetooth", "الشاشة والراديو والبلوتوث", False),
        ("cameras_sensors", "Cameras and parking sensors", "الكاميرات وحساسات الركن", False),
        ("keys", "Keys and remote", "المفاتيح والريموت", False),
        ("horn_wipers", "Horn, wipers and washers", "الزمور والمساحات والبخاخ", False),
    )),
    Category("interior", "Interior & comfort", "الداخلية والراحة", 6, _items(
        ("seats", "Seats, adjustment and wear", "المقاعد (الحركة والاهتراء)", False),
        ("seat_belts", "Seat belts", "أحزمة الأمان", True),
        ("airbags", "Airbags (no warning, not deployed)", "الوسائد الهوائية (سليمة وغير منفجرة)", True),
        ("air_conditioning", "Air conditioning cools", "التكييف يبرّد", False),
        ("heating", "Heating", "التدفئة", False),
        ("dashboard_trim", "Dashboard and trim", "التابلو والكسوات", False),
        ("headliner_carpets", "Headliner and carpets", "سقف المقصورة والسجاد", False),
        ("odour", "No smoke or damp smell", "لا رائحة دخان أو رطوبة", False),
    )),
    Category("road_test", "Road test", "تجربة القيادة", 4, _items(
        ("acceleration", "Acceleration", "التسارع", False),
        ("braking_test", "Straight, even braking", "الكبح مستقيم ومتوازن", True),
        ("cruise_control", "Cruise control", "مثبت السرعة", False),
        ("noise_vibration", "No abnormal noise or vibration", "لا أصوات أو اهتزازات", False),
        ("odometer_check", "Odometer consistent with wear and records", "العداد متوافق مع الاهتراء والسجلات", True),
    )),
    Category("documents", "Documents & history", "الأوراق والتاريخ", 2, _items(
        ("vin_match", "VIN matches documents and body", "رقم الشاصي يطابق الأوراق والهيكل", True),
        ("registration", "Registration papers valid", "أوراق التسجيل سارية", False),
        ("service_records", "Service records", "سجل الصيانة", False),
        ("recalls", "No open manufacturer recalls", "لا استدعاءات مفتوحة من المصنع", False),
    )),
)

ITEMS: dict[str, tuple[Category, Item]] = {item.code: (cat, item) for cat in CATEGORIES for item in cat.items}
EV_ONLY_CATEGORY = "ev_hybrid"
POINTS = {"pass": Decimal(1), "attention": Decimal("0.5"), "fail": Decimal(0)}
CRITICAL_CAP = 59
CERTIFIED_MIN = 80
GRADES = ((90, "A"), (80, "B"), (70, "C"), (60, "D"))


@dataclass(frozen=True)
class Outcome:
    score: int
    grade: str
    critical_failures: tuple[str, ...]
    certified: bool


def evaluate(results: dict[str, str]) -> Outcome:
    """`results`: item code -> pass / attention / fail / na. Items not answered do not count."""
    earned = Decimal(0)
    possible = Decimal(0)
    for category in CATEGORIES:
        answered = [results[i.code] for i in category.items if results.get(i.code) in POINTS]
        if not answered:
            continue
        share = sum(POINTS[r] for r in answered) / len(answered)
        earned += share * category.weight
        possible += category.weight
    score = int((earned / possible * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)) if possible else 0
    critical = tuple(code for code, result in results.items()
                     if result == "fail" and code in ITEMS and ITEMS[code][1].critical)
    if critical:
        score = min(score, CRITICAL_CAP)
    grade = next((letter for minimum, letter in GRADES if score >= minimum), "E")
    return Outcome(score=score, grade=grade, critical_failures=critical,
                   certified=score >= CERTIFIED_MIN and not critical)


def as_options() -> list[dict]:
    return [{"code": c.code, "en": c.en, "ar": c.ar, "weight": c.weight,
             "items": [{"code": i.code, "en": i.en, "ar": i.ar, "critical": i.critical} for i in c.items]}
            for c in CATEGORIES]


ITEM_COUNT = len(ITEMS)
