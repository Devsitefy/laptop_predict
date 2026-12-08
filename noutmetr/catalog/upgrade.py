from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import re

INSTALLATION_RUB = 2_000
SSD_TARIFFS = {512: 6_000, 1024: 12_000}
MAX_AGE = timedelta(hours=36)
RAM_TARIFFS = {
    ("DDR4", 8): 8_000,
    ("DDR4", 16): 12_000,
    ("DDR5", 8): 10_000,
    ("DDR5", 16): 18_500,
}


@dataclass(frozen=True)
class Variant:
    part_no: str
    ram: int
    ssd: int
    source: str


@dataclass(frozen=True)
class Profile:
    name: str
    base: Variant
    ready: tuple[Variant, ...]
    ram_type: str
    ram_module_gb: int
    ram_module_count: int
    ram_recipe: str
    ssd_module_gb: int
    ssd_recipe: str
    ssd_after: int
    differences: str = ""


PROFILES = {
    "t14": Profile(
        "Lenovo ThinkPad T14 Gen 5 (AMD) · Ryzen 7 PRO 8840U",
        Variant("21MC000CUS", 16, 512, "https://psref.lenovo.com/Detail/2487?M=21MC000CUS"),
        (Variant("21MC004YUS", 32, 512, "https://psref.lenovo.com/Detail/?M=21MC004YUS"),),
        "DDR5", 16, 1,
        "Добавить 1 × 16 ГБ DDR5-5600 SO-DIMM в свободный слот (итог: 32 ГБ).",
        1024,
        "Заменить штатный SSD на 1 ТБ M.2 2280 PCIe NVMe. Слот один: перенос данных или переустановка ОС могут понадобиться.",
        1024,
        "Готовый 21MC004YUS с сенсорным экраном, базовый 21MC000CUS без него. Сравнение по ОЗУ и SSD, не полная эквивалентность.",
    ),
    "loq": Profile(
        "Lenovo LOQ 15ARP9 · Ryzen 5 7235HS / RTX 3050",
        Variant("83JC0057PS", 16, 512, "https://psref.lenovo.com/syspool/Sys/PDF/LOQ/LOQ_15ARP9/LOQ_15ARP9_Spec.pdf"),
        (),
        "DDR5", 16, 2,
        "Заменить штатную память комплектом 2 × 16 ГБ DDR5-4800 SO-DIMM (итог: 32 ГБ).",
        512,
        "Добавить SSD 512 ГБ M.2 2242 PCIe NVMe в свободный слот с подходящим креплением. Штатные 512 ГБ остаются: суммарно 1 ТБ на двух SSD.",
        1024,
    ),
    "v15-irl": Profile(
        "Lenovo V15 G5 IRL · Intel Core i7-13620H",
        Variant("83HF00JGUS", 16, 512, "https://www.regard.ru/api/site/files/goodspdf/download/38072#page=2"),
        (),
        "DDR5", 16, 1,
        "Добавить 1 × 16 ГБ DDR5-5200 SO-DIMM в свободный слот (итог: 32 ГБ).",
        1024,
        "Заменить штатный SSD на 1 ТБ M.2 2242 PCIe NVMe. Слот один: перенос данных или переустановка ОС могут понадобиться.",
        1024,
    ),
}


def offers_for(rows, variant):
    pattern = re.compile(rf"(?<![A-Z0-9]){re.escape(variant.part_no)}(?![A-Z0-9_-])", re.I | re.ASCII)
    offers = []
    for row in rows:
        try:
            if (
                row["brand"].strip().casefold() == "lenovo"
                and pattern.search(row["name"])
                and int(row["ram_gb"]) == variant.ram
                and int(row["ssd_gb"]) == variant.ssd
                and int(row["price_rub"]) > 0
            ):
                offers.append(row)
        except (KeyError, ValueError, TypeError):
            continue
    return offers


def fresh(value, now):
    try:
        age = now - datetime.fromisoformat(value)
        return timedelta(0) <= age <= MAX_AGE
    except (TypeError, ValueError):
        return False


def parts_needed(profile, ram, ssd):
    parts = []

    if profile.base.ram < ram:
        unit_price = RAM_TARIFFS.get((profile.ram_type, profile.ram_module_gb))
        parts.append({"kind": "ОЗУ", "recipe": profile.ram_recipe,
                      "unit_price": unit_price, "quantity": profile.ram_module_count,
                      "price": unit_price * profile.ram_module_count if unit_price is not None else None})
    if profile.base.ssd < ssd:
        unit_price = SSD_TARIFFS.get(profile.ssd_module_gb)
        parts.append({"kind": "SSD", "recipe": profile.ssd_recipe, "unit_price": unit_price,
                      "quantity": 1, "price": unit_price})

    return parts


def compare(rows, profile, ram, ssd, now=None):
    now = now or datetime.now(timezone.utc)
    rows = [row for row in rows if fresh(row.get("observed_at"), now)]
    base_offers = offers_for(rows, profile.base)
    eligible = [
        row for variant in (profile.base, *profile.ready)
        if variant.ram >= ram and variant.ssd >= ssd
        for row in offers_for(rows, variant)
    ]
    ready = min(eligible, key=lambda row: int(row["price_rub"]), default=None)
    base = min(base_offers, key=lambda row: int(row["price_rub"]), default=None)
    parts = parts_needed(profile, ram, ssd)

    missing_price = any(part["price"] is None for part in parts)
    total = None
    if base and parts and not missing_price:
        total = int(base["price_rub"]) + sum(part["price"] for part in parts) + INSTALLATION_RUB
    break_even = int(ready["price_rub"]) - int(base["price_rub"]) - INSTALLATION_RUB if ready and base and parts else None
    difference = int(ready["price_rub"]) - total if ready and total is not None else None
    return {
        "ready": ready, "base": base, "parts": parts, "total": total,
        "difference": difference, "break_even": break_even, "missing_price": missing_price,
        "labor": INSTALLATION_RUB,
        "ram_after": max(profile.base.ram, ram),
        "ssd_after": profile.ssd_after if profile.base.ssd < ssd else profile.base.ssd,
    }
