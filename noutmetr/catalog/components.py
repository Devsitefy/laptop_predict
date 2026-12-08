import re
import unicodedata
from collections import Counter


def clean(value):
    s = unicodedata.normalize("NFKC", value).translate({ord(c): "-" for c in "‐‑‒–—−"})
    return " ".join(s.replace("®", "").replace("™", "").split())


def token(value):
    return re.sub(r"[^a-z0-9а-я]+", "", clean(value).casefold())


BRANDS = {
    "hp": "HP", "hpinc": "HP", "hewlettpackard": "HP", "asus": "ASUS", "msi": "MSI",
    "microstar": "MSI", "microstarinternational": "MSI", "dell": "Dell", "lenovo": "Lenovo",
    "acer": "Acer", "apple": "Apple", "gigabyte": "Gigabyte", "huawei": "Huawei", "honor": "Honor",
    "iru": "iRU", "osio": "OSiO", "chuwi": "Chuwi", "thunderobot": "Thunderobot",
}


def brand_label(value):
    s = clean(value)
    return BRANDS.get(token(s), s.casefold().capitalize())


def cpu_label(value):
    s = clean(value)
    s = re.sub(r"\s+\d+(?:[.,]\d+)?\s*(?:GHz|ГГц)\b.*$", "", s, flags=re.I)
    s = re.sub(r"\s*\(\d+\s*(?:cores?|ядер|ядра)\)\s*$", "", s, flags=re.I)
    s = re.sub(r"\s*-\s*", " ", s)
    apple = re.fullmatch(r"(?:apple +)?(?:m +)?([ma]\d{1,2})(?: +(pro|max|ultra))?", s, re.I)
    if apple:
        return "Apple " + apple[1].upper() + (" " + apple[2].title() if apple[2] else "")
    intel = re.fullmatch(r"(?:intel +)?(?:core *)?i([3579])\s*(\d{3,5}[a-z0-9]{0,4})(?: +(plus))?", s, re.I)
    if intel:
        return f"Intel Core i{intel[1]} {intel[2].upper()}" + (" Plus" if intel[3] else "")
    core = re.fullmatch(r"(?:intel +)?core +(ultra +)?([3579])\s*(\d{3,4}[a-z]{0,3})(?: +(plus))?", s, re.I)
    if core:
        return f"Intel Core {'Ultra ' if core[1] else ''}{core[2]} {core[3].upper()}" + (" Plus" if core[4] else "")
    ryzen = re.fullmatch(r"(?:amd +)?ryzen +(ai +)?([3579])\s*(pro\s+)?([a-z]?\s*\d{2,5}[a-z]{0,5})(?: +(pro|plus))?", s, re.I)
    if ryzen:
        is_pro = ryzen[3] or (ryzen[5] and ryzen[5].lower() == "pro")
        add_plus = ryzen[5] and ryzen[5].lower() == "plus"
        return f"AMD Ryzen {'AI ' if ryzen[1] else ''}{ryzen[2]} {'PRO ' if is_pro else ''}{ryzen[4].upper().replace(' ', '')}" + (" Plus" if add_plus else "")
    ncpu = re.fullmatch(r"(?:intel +)?(?:processor +)?(n\d{2,4})", s, re.I)
    if ncpu:
        return "Intel " + ncpu[1].upper()
    return s


RTX = set(("2050 2060 2070 2080 3050 3060 3070 3080 3090 4050 4060 4070 4080 4090 "
           "5050 5060 5070 5080 5090").split())
GTX = set("1050 1060 1070 1080 1650 1660".split())
MX = set("110 130 150 230 250 330 350 450 550 570".split())


def gpu_label(value):
    s = clean(value)
    s = re.sub(r"\s*[-,]?\s*\b\d+\s*(?:MB|GB|МБ|ГБ)\b.*$", "", s, flags=re.I)
    s = re.sub(r"\s+(?:для ноутбуков?|laptop(?: gpu)?|mobile)\s*$", "", s, flags=re.I)
    compact = token(s)
    nvidia = re.fullmatch(r"(nvidia|geforce|nvidiageforce)?(rtx|gtx|mx)?(\d{3,4})(tisuper|super|ti)?(maxq)?", compact)
    if nvidia:
        family, number = nvidia[2], nvidia[3]
        if not family:
            family = "rtx" if number in RTX else ("gtx" if number in GTX else None)
        if family and number in {"rtx": RTX, "gtx": GTX, "mx": MX}[family]:
            suffix = {"ti": " Ti", "super": " SUPER", "tisuper": " Ti SUPER", None: ""}[nvidia[4]]
            return f"NVIDIA GeForce {family.upper()} {number}{suffix}" + (" Max-Q" if nvidia[5] else "")
    amd = re.fullmatch(r"(?:amd)?radeon(?:graphics)?(rx)?(\d{3,4}[a-z]{0,3})", compact)
    if amd:
        return "AMD Radeon " + ("RX " if amd[1] else "") + amd[2].upper()
    arc = re.fullmatch(r"(?:intel)?arc(?:graphics)?([ab]?\d{3}[tv]?)", compact)
    if arc:
        return "Intel Arc " + arc[1].upper()
    return {
        "radeon": "AMD Radeon Graphics", "radeongraphics": "AMD Radeon Graphics", "amdradeongraphics": "AMD Radeon Graphics",
        "arc": "Intel Arc Graphics", "arcgraphics": "Intel Arc Graphics", "intelarcgraphics": "Intel Arc Graphics",
        "uhdgraphics": "Intel UHD Graphics", "inteluhdgraphics": "Intel UHD Graphics",
        "irisxe": "Intel Iris Xe Graphics", "intelirisxe": "Intel Iris Xe Graphics",
        "irisxegraphics": "Intel Iris Xe Graphics", "intelirisxegraphics": "Intel Iris Xe Graphics",
        "intelgraphics": "Intel Graphics", "неуказана": "Не указана", "": "Не указана",
    }.get(compact, s)


LABELS = {"brand": brand_label, "cpu": cpu_label, "gpu": gpu_label}


def key(kind, value):
    return token(LABELS[kind](value))


def label_options(field, values):
    choices = {}
    counts = Counter(values)
    for value in sorted(counts, key=lambda x: (-counts[x], x.casefold(), x)):
        canonical = LABELS[field](value)
        choices.setdefault(token(canonical), canonical)
    return sorted(choices.values(), key=str.casefold)
