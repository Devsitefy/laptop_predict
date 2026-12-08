from collections import Counter
from statistics import median

from noutmetr.catalog.components import key


def cpu_key(value):
    return key("cpu", value)


def gpu_key(value):
    gpu = key("gpu", value)
    return "" if gpu == "неуказана" else gpu


def search_offers(rows, cfg):
    cpu, gpu = cpu_key(cfg["cpu"]), gpu_key(cfg["gpu"])
    exact, close = [], []
    for row in rows:
        if cfg["brand"] and key("brand", row["brand"]) != key("brand", cfg["brand"]):
            continue
        if not gpu or (cpu_key(row["cpu"]), gpu_key(row["gpu"])) != (cpu, gpu):
            continue
        ram, ssd, screen = int(row["ram_gb"]), int(row["ssd_gb"]), float(row["screen_in"])
        want_ram, want_ssd, want_screen = cfg["ram_gb"], cfg["ssd_gb"], cfg["screen_in"]
        delta_screen = abs(screen - want_screen)
        if ram < want_ram or ssd < want_ssd or delta_screen > 1.1 or ram > 2 * want_ram or ssd > 2 * want_ssd:
            continue
        changes = []
        if ram != want_ram:
            changes.append(f"ОЗУ: {ram} вместо {want_ram} ГБ")
        if ssd != want_ssd:
            changes.append(f"SSD: {ssd} вместо {want_ssd} ГБ")
        if delta_screen > .01:
            changes.append(f"Экран: {screen:g}″ вместо {want_screen:g}″")
        enriched = {**row, "changes": changes}
        (close if changes else exact).append(enriched)

    price = lambda r: int(r["price_rub"])
    exact.sort(key=price)
    close.sort(key=lambda r: (len(r["changes"]), price(r)))
    stores = len({r["store"] for r in exact})
    reference = round(median(map(price, exact))) if len(exact) >= 3 and stores >= 2 else None
    if reference:
        for row in exact:
            row["delta_percent"] = round((price(row) / reference - 1) * 100, 1)
    budget = cfg.get("budget")
    visible = lambda group: [r for r in group if not budget or price(r) <= budget]
    filtered, alternatives = visible(exact), visible(close)
    return {
        "exact": filtered[:8], "alternatives": alternatives[:6],
        "exact_count": len(exact), "within_budget": len(filtered), "alternatives_count": len(alternatives),
        "stores": stores, "reference": reference, "budget": budget,
        "lowest": price(exact[0]) if exact else None,
    }


def demo_configurations(rows):
    groups = Counter((cpu_key(r["cpu"]), gpu_key(r["gpu"]), r["ram_gb"], r["ssd_gb"], r["screen_in"])
                     for r in rows)
    out = []
    for label, discrete in [("Для работы", False), ("Для игр", True)]:
        candidates = [r for r in rows if gpu_key(r["gpu"]) and
                      gpu_key(r["gpu"]).startswith(("nvidiageforce", "amdradeonrx")) == discrete]
        if candidates:
            row = max(candidates, key=lambda r: groups[(cpu_key(r["cpu"]), gpu_key(r["gpu"]), r["ram_gb"],
                                                        r["ssd_gb"], r["screen_in"])])
            out.append({"label": label, "sku": row["sku"]})
    return out


def search_parts(rows, cpu="", gpu="", brand="", budget=None):
    target_cpu = cpu_key(cpu) if cpu else ""
    target_gpu = gpu_key(gpu) if gpu else ""
    if not (target_cpu or target_gpu) or (gpu and not target_gpu):
        return []
    target_brand = key("brand", brand) if brand else ""
    offers = [
        row for row in rows
        if (not target_cpu or cpu_key(row["cpu"]) == target_cpu)
        and (not target_gpu or gpu_key(row["gpu"]) == target_gpu)
        and (not target_brand or key("brand", row["brand"]) == target_brand)
        and (budget is None or int(row["price_rub"]) <= budget)
    ]
    return sorted(offers, key=lambda row: (int(row["price_rub"]), row["store"], row["sku"]))
