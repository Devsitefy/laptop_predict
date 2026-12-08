import re
from collections import Counter

from noutmetr.catalog.components import clean
from noutmetr.catalog.upgrade import PROFILES, RAM_TARIFFS, SSD_TARIFFS, offers_for, parts_needed
from noutmetr.catalog.upgrade_platforms import platform_for

EXACT_16 = (
    (re.compile(r"(?<![A-Z0-9])21SK0030GQ(?![A-Z0-9_-])", re.I),
     "https://psref.lenovo.com/Detail/2692?M=21SK0030GQ"),
    (re.compile(r"(?<![A-Z0-9])21SJ002AGQ(?![A-Z0-9_-])", re.I),
     "https://psref.lenovo.com/Detail/2691?M=21SJ002AGQ"),
)


def make_plan(parts, ram, ssd, source, basis):
    return {"parts": parts, "ram": ram, "ssd": ssd, "source": source, "basis": basis}


def plan_for(row, stock, target_ram, target_ssd):
    if stock["ram"] >= target_ram and stock["ssd"] >= target_ssd:
        return None

    for profile in PROFILES.values():
        if not offers_for((row,), profile.base):
            continue
        ram = 32 if stock["ram"] < target_ram else stock["ram"]
        ssd = profile.ssd_after if stock["ssd"] < target_ssd else stock["ssd"]
        if ram >= target_ram and ssd >= target_ssd:
            return make_plan(parts_needed(profile, target_ram, target_ssd),
                             ram, ssd, profile.base.source, "Точный артикул")
        break

    platform = platform_for(row)
    if platform is None:
        return None
    ram, ssd = stock["ram"], stock["ssd"]
    parts = []
    source = platform.source
    basis = "Платформа производителя"
    if ram < target_ram:
        if not platform.ram_slots or platform.ram_max is None or target_ram > platform.ram_max:
            return None
        name = clean(row.get("name") or "")
        known_single = next((url for matcher, url in EXACT_16 if matcher.search(name)), None)
        if known_single and platform.brand == "Lenovo" and ram == 16 and 16 < target_ram <= 32:
            modules = (16,)
            ram = 32
            heading = "Добавить в свободный слот"
            source, basis = known_single, "Точный артикул"
        else:
            candidates = [
                (sum(RAM_TARIFFS[(platform.ram_type, g)] for g in modules), sum(modules), modules)
                for modules in [(8,), (16,), (8, 8), (8, 16), (16, 16)]
                if len(modules) <= platform.ram_slots and
                target_ram <= sum(modules) + platform.soldered <= platform.ram_max
            ]
            if not candidates:
                return None
            _, total_ram, modules = min(candidates)
            ram = total_ram + platform.soldered
            heading = ("Заменить сменный модуль" if platform.soldered else
                       "Заменить штатные планки (их раскладка не подтверждена)")
        combo = " + ".join(f"{size} ГБ" for size in modules)
        parts.append({"kind": "ОЗУ", "price": sum(RAM_TARIFFS[(platform.ram_type, g)] for g in modules),
                      "recipe": f"{heading}: {combo} {platform.ram_type} SO-DIMM, итог {ram} ГБ."})

    if ssd < target_ssd:
        if not platform.ssd_form:
            return None
        size = next((size for size in SSD_TARIFFS if size >= target_ssd), None)
        if size is None:
            return None
        label = "1 ТБ" if size == 1024 else f"{size} ГБ"
        parts.append({"kind": "SSD", "price": SSD_TARIFFS[size],
                      "recipe": f"Заменить основной SSD на {label} M.2 {platform.ssd_form} NVMe. Возможно, потребуется перенос данных."})
        ssd = size
    return make_plan(parts, ram, ssd, source, basis)


def compatibility(row):
    platform = platform_for(row)
    if platform is None:
        return {"ram": "Не проверено", "ssd": "Не проверено", "source": None,
                "ram_code": "unknown", "ssd_code": "unknown"}
    if platform.ram_slots == 0:
        ram, ram_code = "Не поддерживается", "no"
    elif platform.ram_slots:
        ram = f"Подтверждён до {platform.ram_max} ГБ по спецификации"
        ram_code = "yes"
    elif platform.ram_max:
        ram, ram_code = f"Есть подтверждённый лимит {platform.ram_max} ГБ; слоты не проверены", "limit"
    else:
        ram, ram_code = "Не проверено", "unknown"
    if platform.ssd_locked:
        ssd, ssd_code = "Не поддерживается", "no"
    elif platform.ssd_form:
        ssd, ssd_code = f"Подтверждена замена SSD M.2 {platform.ssd_form} NVMe", "yes"
    else:
        ssd, ssd_code = "Не проверено", "unknown"
    return {"ram": ram, "ssd": ssd, "source": platform.source, "platform": platform.name,
            "ram_code": ram_code, "ssd_code": ssd_code}


def coverage_stats(rows):
    counts = Counter()
    groups = set()
    for row in rows:
        status = compatibility(row)
        counts["total"] += 1
        if status["source"]:
            counts["checked"] += 1
        if "yes" in (status["ram_code"], status["ssd_code"]):
            counts["upgradeable"] += 1
            groups.add(status["platform"])
        if status["ram_code"] == status["ssd_code"] == "no":
            counts["locked"] += 1
        if status["ram_code"] == "limit":
            counts["limit"] += 1
        if not status["source"]:
            counts["unknown"] += 1
        try:
            ram, ssd = int(row["ram_gb"]), int(row["ssd_gb"])
        except (KeyError, ValueError, TypeError):
            continue
        if ram == 16 and ssd >= 512:
            counts["targets"] += 1
            if plan_for(row, {"ram": ram, "ssd": ssd}, 32, 512):
                counts["to32"] += 1
    counts["groups"] = len(groups)
    return {f: counts[f] for f in ("total", "checked", "upgradeable", "locked", "limit", "unknown",
                                    "targets", "to32", "groups")}


if __name__ == "__main__":
    import json
    from noutmetr.catalog.repository import catalog

    print(json.dumps(coverage_stats(catalog()), ensure_ascii=False, indent=2))
