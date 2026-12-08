import re
from datetime import datetime, timezone

from noutmetr.catalog.components import cpu_label, key, label_options, token
from noutmetr.catalog.upgrade import INSTALLATION_RUB, PROFILES, fresh, offers_for, parts_needed

CPU_FAMILY = re.compile(r"(Intel Core (?:i[3579]|(?:Ultra )?[3579])|AMD Ryzen (?:AI )?[3579])\s", re.I)
CPU_ALIASES = {
    alias: f"intelcorei{tier}"
    for tier in "3579"
    for alias in (f"i{tier}", f"inteli{tier}", f"corei{tier}", f"интелай{tier}", f"ай{tier}")
}
CPU_ALIASES.update({"интелай17": "intelcorei7", "ай17": "intelcorei7"})
CPU_ALIASES.update({
    alias: f"amdryzen{tier}"
    for tier in "3579"
    for alias in (f"ryzen{tier}", f"райзен{tier}")
})


def family(value):
    match = CPU_FAMILY.match(cpu_label(value))
    return match[1] if match else ""


def cpu_matches(value, requested):
    if not requested:
        return True
    requested_key = CPU_ALIASES.get(token(requested), key("cpu", requested))
    return requested_key in {key("cpu", value), token(family(value))}


def cpu_options(rows):
    vals = [row["cpu"] for row in rows if row.get("cpu")]
    families = sorted({group for value in vals if (group := family(value))}, key=str.casefold)
    return families, label_options("cpu", vals)


def ranked_search(rows, cpu, gpu, ram, ssd, now=None, *, brand="", screen=None, budget=None):
    now = now or datetime.now(timezone.utc)
    ready, candidates = [], []

    for row in rows:
        try:
            if not cpu_matches(row["cpu"], cpu) or (gpu and key("gpu", row["gpu"]) != key("gpu", gpu)):
                continue
            if brand and key("brand", row.get("brand", "")) != key("brand", brand):
                continue
            if screen is not None and float(row["screen_in"]) != screen:
                continue
            if not fresh(row.get("observed_at"), now):
                continue
            stock = {"ram": int(row["ram_gb"]), "ssd": int(row["ssd_gb"]), "price": int(row["price_rub"])}
            if min(stock.values()) <= 0:
                continue
        except (KeyError, ValueError, TypeError):
            continue
        if stock["ram"] >= ram and stock["ssd"] >= ssd:
            ready.append({"row": row, "total": stock["price"], "parts": [], "install": 0, "source": None,
                          "ram": stock["ram"], "ssd": stock["ssd"]})
        else:
            candidates.append((row, stock))

    upgrades = []
    for row, stock in candidates:
        for profile in PROFILES.values():
            if not offers_for((row,), profile.base):
                continue
            ram_after = 32 if stock["ram"] < ram else stock["ram"]
            ssd_after = profile.ssd_after if stock["ssd"] < ssd else stock["ssd"]
            if ram_after < ram or ssd_after < ssd:
                continue
            parts = parts_needed(profile, ram, ssd)
            if not parts or any(part["price"] is None for part in parts):
                continue
            total = stock["price"] + INSTALLATION_RUB + sum(part["price"] for part in parts)
            upgrades.append({"row": row, "total": total, "parts": parts, "install": INSTALLATION_RUB,
                             "source": profile.base.source, "ram": ram_after, "ssd": ssd_after})
            break

    if budget is not None:
        ready = [item for item in ready if item["total"] <= budget]
        upgrades = [item for item in upgrades if item["total"] <= budget]
    results = sorted(ready + upgrades, key=lambda x: (x["total"], bool(x["parts"]), x["row"]["name"]))
    cheapest_ready = min((item["total"] for item in ready), default=None)
    return {
        "results": results, "ready_count": len(ready), "upgrade_count": len(upgrades),
        "cheapest_ready": cheapest_ready,
    }
