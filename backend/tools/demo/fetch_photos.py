"""Downloads real, freely licensed car photos for the realistic demo data:  python -I tools/demo/fetch_photos.py

Source: Wikimedia Commons (CC0 / public domain / CC BY / CC BY-SA only). Every kept photo is re-encoded (resized
JPEG) and its author, licence and source page are written to photos/<group>/credits.json and photos/CREDITS.md,
so the attribution travels with the files. Photos are cached: a group that already has enough photos is skipped.
The photos folder is git-ignored; run this once before `python -m tools.demo.seed_realistic`.
"""
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = HERE / "photos"
API = "https://commons.wikimedia.org/w/api.php"
HEADERS = {"User-Agent": "DoctorMotorsDemoSeed/1.0 (local development seed script; python-urllib)"}
LICENCES = ("cc0", "public domain", "cc by", "cc-by", "pdm")
SKIP_WORDS = ("logo", "badge", "emblem", "engine", "crash", "wreck", "accident", "police", "polizei", "taxi",
              "rally", "racing", "race", "concept", "model car", "toy", "lego", "diecast", "scale", "museum", "drawing",
              "sketch", "brochure", "advert", "patent", "wheel", "tire", "tyre", "seat belt", "ambulance",
              "military", "army", "limousine", "hearse", "tuning", "modified", "drift", "burnt",
              "damaged", "rusty", "abandoned", "pickup truck bed", "chassis", "cutaway", "x-ray", "assembly", "factory",
              "production line", "crash test", "euro ncap", "show car", "prototype", "camouflage", "mule")
SKIP = re.compile(r"\b(" + "|".join(re.escape(word) for word in SKIP_WORDS) + r")s?\b")
WANT = 7  # photos per group (exterior first, then rear, then interior)
MAX_WIDTH = 1600

# group: (search terms, words a title must contain (any of each tuple))
GROUPS: dict[str, tuple[str, tuple[tuple[str, ...], ...]]] = {
    "toyota-corolla-e210": ("Toyota Corolla E210 sedan", (("corolla",),)),
    "toyota-camry-xv70": ("Toyota Camry XV70", (("camry",),)),
    "toyota-rav4-xa50": ("Toyota RAV4 XA50", (("rav4", "rav 4"),)),
    "toyota-land-cruiser-200": ("Toyota Land Cruiser 200 J200", (("land cruiser", "landcruiser"),)),
    "toyota-hilux-an120": ("Toyota Hilux 2021", (("hilux",),)),
    "toyota-prado-j150": ("Toyota Land Cruiser Prado J150", (("prado", "j150"),)),
    "toyota-yaris-xp210": ("Toyota Yaris XP210 hatchback", (("yaris",),)),
    "hyundai-elantra-cn7": ("Hyundai Elantra CN7", (("elantra", "avante"),)),
    "hyundai-tucson-nx4": ("Hyundai Tucson NX4", (("tucson",),)),
    "hyundai-santa-fe-tm": ("Hyundai Santa Fe TM facelift", (("santa fe",),)),
    "hyundai-sonata-dn8": ("Hyundai Sonata DN8", (("sonata",),)),
    "hyundai-ioniq-5": ("Hyundai Ioniq 5", (("ioniq 5", "ioniq5"),)),
    "hyundai-accent-hc": ("Hyundai Accent HC sedan", (("accent", "verna", "solaris"),)),
    "kia-sportage-nq5": ("Kia Sportage NQ5", (("sportage",),)),
    "kia-sorento-mq4": ("Kia Sorento MQ4", (("sorento",),)),
    "kia-cerato-bd": ("Kia Cerato BD sedan", (("cerato", "forte", "k3"),)),
    "kia-rio-yb-sedan": ("Kia Rio 2018 sedan", (("rio",),)),
    "kia-ev6": ("Kia EV6", (("ev6",),)),
    "kia-picanto-ja": ("Kia Picanto JA", (("picanto", "morning"),)),
    "nissan-patrol-y62": ("Nissan Patrol Y62", (("patrol", "armada"),)),
    "nissan-x-trail-t32": ("Nissan X-Trail T32", (("x-trail", "xtrail", "rogue"),)),
    "nissan-sunny-n18": ("Nissan Almera N18", (("sunny", "almera", "versa"),)),
    "mitsubishi-pajero-v90": ("Mitsubishi Pajero 2016", (("pajero", "montero", "shogun"),)),
    "mitsubishi-l200-2019": ("Mitsubishi L200 2016", (("l200", "triton"),)),
    "mercedes-c-w205": ("Mercedes-Benz W205 C-Class sedan", (("w205", "c-class", "c class", "c 200", "c200", "c 300"),)),
    "mercedes-e-w213": ("Mercedes-Benz W213 E-Class sedan", (("w213", "e-class", "e class", "e 200", "e 300"),)),
    "mercedes-glc-x253": ("Mercedes-Benz GLC X253", (("glc",),)),
    "bmw-3-g20": ("BMW G20 3 Series sedan", (("g20", "3 series", "320", "330"),)),
    "bmw-x5-g05": ("BMW X5 G05", (("x5", "g05"),)),
    "bmw-5-g30": ("BMW G30 5 Series", (("g30", "5 series", "520", "530"),)),
    "vw-golf-8": ("Volkswagen Golf VIII", (("golf",),)),
    "vw-tiguan-ad": ("Volkswagen Tiguan second generation", (("tiguan",),)),
    "honda-civic-10": ("Honda Civic tenth generation sedan", (("civic",),)),
    "honda-cr-v-5": ("Honda CR-V fifth generation", (("cr-v", "crv"),)),
    "mazda-cx5-kf": ("Mazda CX-5 KF second generation", (("cx-5", "cx5"),)),
    "lexus-es-xz10": ("Lexus ES 300h 2019", (("lexus es", "es 300", "es300", "es 250", "es 350"),)),
    "lexus-lx-570": ("Lexus LX 570", (("lx 570", "lx570", "lexus lx"),)),
    "chery-tiggo-7-pro": ("Chery Tiggo 7 Pro", (("tiggo",),)),
    "geely-coolray": ("Geely Coolray Binyue", (("coolray", "binyue"),)),
    "byd-atto-3": ("BYD Atto 3 Yuan Plus", (("atto", "yuan plus"),)),
    "mg-zs": ("MG ZS SUV", (("mg zs", "zs"),)),
    "tesla-model-3": ("Tesla Model 3", (("model 3",),)),
    "range-rover-l405": ("Range Rover L405", (("range rover", "l405"),)),
    "jeep-wrangler-jl": ("Jeep Wrangler JL", (("wrangler",),)),
    "ford-ranger-t6": ("Ford Ranger T6 2019", (("ranger",),)),
    "peugeot-3008-p84": ("Peugeot 3008 second generation", (("3008",),)),
    "peugeot-301": ("Peugeot 301 sedan", (("301",),)),
    "renault-duster-2": ("Dacia Duster second generation Renault Duster", (("duster",),)),
    "renault-logan-2": ("Dacia Logan 2017", (("logan",),)),
    "suzuki-jimny-jb74": ("Suzuki Jimny JB74", (("jimny",),)),
    "skoda-octavia-4": ("Skoda Octavia IV", (("octavia",),)),
    "chevrolet-tahoe-gmt-k2": ("Chevrolet Tahoe 2018", (("tahoe",),)),
}


def fetch(url: str, limit: int | None = None) -> bytes:
    """GET with a polite back-off: Wikimedia answers 429 when asked too fast."""
    for attempt in range(7):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=60) as response:
                return response.read(limit) if limit else response.read()
        except Exception as error:
            if attempt == 6:
                raise
            wait = 20 * (attempt + 1) if "429" in str(error) else 3 * (attempt + 1)
            print(f"   retry in {wait}s ({error})", flush=True)
            time.sleep(wait)
    return b""


def api(params: dict) -> dict:
    return json.loads(fetch(f"{API}?{urllib.parse.urlencode({**params, 'format': 'json'})}"))


def search(terms: str, limit: int = 40) -> list[dict]:
    data = api({"action": "query", "generator": "search", "gsrnamespace": 6, "gsrsearch": f"{terms} filetype:bitmap",
                "gsrlimit": limit, "prop": "imageinfo", "iiprop": "url|size|extmetadata|mime",
                "iiurlwidth": MAX_WIDTH})
    pages = sorted((data.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 999))
    return pages


def strip_html(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", value or "")).strip()


def usable(page: dict, must: tuple[tuple[str, ...], ...], kind: str) -> dict | None:
    title = page["title"].lower()
    info = (page.get("imageinfo") or [{}])[0]
    meta = info.get("extmetadata", {})
    licence = strip_html(meta.get("LicenseShortName", {}).get("value", ""))
    if not any(word in licence.lower() for word in LICENCES) or "nc" in licence.lower().split("-"):
        return None
    if info.get("mime") not in ("image/jpeg", "image/png", "image/webp"):
        return None
    if SKIP.search(title):
        return None
    if not all(any(token in title for token in group) for group in must):
        return None
    interior = any(word in title for word in ("interior", "dashboard", "cockpit", "inside", "innenraum"))
    if (kind == "interior") != interior:
        return None
    width, height = info.get("width", 0), info.get("height", 0)
    if width < 1200 or not height or not 1.25 <= width / height <= 2.1:
        return None
    return {"title": page["title"], "thumb": info.get("thumburl") or info.get("url"), "page": info.get("descriptionurl"),
            "licence": licence, "licence_url": meta.get("LicenseUrl", {}).get("value", ""),
            "author": strip_html(meta.get("Artist", {}).get("value", ""))[:200] or "Unknown"}


def download(item: dict, target: Path) -> bool:
    try:
        raw = fetch(item["thumb"], 25_000_000)
        image = Image.open(io.BytesIO(raw))
        image = image.convert("RGB")
        if image.width > MAX_WIDTH:
            image = image.resize((MAX_WIDTH, round(image.height * MAX_WIDTH / image.width)), Image.LANCZOS)
        image.save(target, format="JPEG", quality=82, optimize=True, progressive=True)
        return True
    except Exception as error:
        print(f"   skip {item['title']}: {error}")
        return False


def fetch_group(group: str, terms: str, must: tuple[tuple[str, ...], ...]) -> list[dict]:
    folder = OUT / group
    credits_file = folder / "credits.json"
    if credits_file.exists():
        credits = json.loads(credits_file.read_text(encoding="utf-8"))
        if len(credits) >= WANT - 2:
            return credits
    folder.mkdir(parents=True, exist_ok=True)
    plan = [("front", terms, 4), ("rear", f"{terms} rear", 2), ("interior", f"{terms} interior", 1)]
    chosen: list[dict] = []
    seen: set[str] = set()
    for kind, query, count in plan:
        picked = 0
        for page in search(query):
            if picked >= count:
                break
            item = usable(page, must, "interior" if kind == "interior" else "exterior")
            if not item or item["title"] in seen:
                continue
            seen.add(item["title"])
            item["kind"] = kind
            chosen.append(item)
            picked += 1
        time.sleep(2)
    # top up with any further exterior shot when a kind came back short
    if len(chosen) < WANT:
        for page in search(terms, 50):
            if len(chosen) >= WANT:
                break
            item = usable(page, must, "exterior")
            if item and item["title"] not in seen:
                seen.add(item["title"])
                item["kind"] = "front"
                chosen.append(item)
    kept = []
    for index, item in enumerate(chosen, start=1):
        name = f"{index:02d}.jpg"
        if download(item, folder / name):
            kept.append({**{k: v for k, v in item.items() if k != "thumb"}, "file": name})
        time.sleep(1.5)
    credits_file.write_text(json.dumps(kept, ensure_ascii=False, indent=1), encoding="utf-8")
    return kept


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    OUT.mkdir(exist_ok=True)
    only = set(sys.argv[1:])
    lines = ["# Demo photo credits", "", "Photos from Wikimedia Commons, used under their free licences (see each file page).", ""]
    for group, (terms, must) in GROUPS.items():
        if only and group not in only:
            continue
        print(f"{group}: ", end="", flush=True)
        credits = fetch_group(group, terms, must)
        print(len(credits))
        for item in credits:
            lines.append(f"- `{group}/{item['file']}` — {item['title'][5:]} — {item['author']} — {item['licence']} — {item['page']}")
    if not only:
        (OUT / "CREDITS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
