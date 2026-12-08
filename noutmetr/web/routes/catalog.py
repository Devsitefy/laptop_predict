from datetime import datetime, timedelta, timezone
from statistics import median

from fastapi import APIRouter, HTTPException, Query, Request

from noutmetr.catalog.components import LABELS, key as component_key, label_options
from noutmetr.catalog.history import observations
from noutmetr.catalog.matching import cpu_key, gpu_key, search_parts
from noutmetr.catalog.repository import catalog
from noutmetr.catalog.upgrade import fresh
from noutmetr.catalog.upgrade_coverage import compatibility, plan_for
from noutmetr.catalog.upgrade_search import ranked_search
from noutmetr.config import DATA_DIR as DATA
from noutmetr.web.presentation import templates
from noutmetr.web.price_advice import evaluate_offer

router = APIRouter()


@router.get("/catalog")
def index(request: Request, q: str = "", brand: str = "", store: str = "", ram: int = 0, page: int = 1):
    rows = catalog()
    brands = label_options("brand", [r["brand"] for r in rows])
    gpu_query = component_key("gpu", q) if q else ""
    cpu_query = component_key("cpu", q) if q else ""
    items = [r for r in rows if (not brand or component_key("brand", r["brand"]) == component_key("brand", brand)) and (not store or r["store"] == store) and int(r["ram_gb"]) >= ram
             and (not q.strip() or
                  gpu_query == gpu_key(r["gpu"]) or cpu_query == cpu_key(r["cpu"]) or
                  all(word in (" ".join([r["name"], r["cpu"], r["gpu"],
                                         LABELS["cpu"](r["cpu"]), LABELS["gpu"](r["gpu"])]).casefold())
                      for word in q.casefold().split()))]
    items.sort(key=lambda r: int(r["price_rub"]))
    page = min(max(page, 1), max(1, (len(items) + 23) // 24))
    return templates.TemplateResponse(request, "index.html", {
        "rows": items[(page - 1) * 24:page * 24], "total": len(items), "all_count": len(rows),
        "q": q, "brand": brand, "brands": brands, "store": store, "stores": sorted({r["store"] for r in rows}), "ram": ram, "page": page, "has_next": page * 24 < len(items),
        "stamp": max(r["observed_at"] for r in rows)[:16].replace("T", " ") if rows else "",
    })


@router.get("/search")
def component_search(
    request: Request,
    cpu: str = Query("", max_length=100),
    gpu: str = Query("", max_length=100),
    brand: str = Query("", max_length=100),
    budget: str = Query("", max_length=10),
    page: int = Query(1, ge=1),
):
    rows = catalog()
    cpu, gpu, brand = cpu.strip(), gpu.strip(), brand.strip()
    budget_value = int(budget) if budget.isascii() and budget.isdecimal() else None
    invalid_budget = bool(budget) and (budget_value is None or not 5000 <= budget_value <= 2_000_000)
    selected = bool(cpu or gpu)
    results = search_parts(rows, cpu, gpu, brand, budget_value) if selected and not invalid_budget else []
    count = len(results)
    page_count = max(1, (count + 23) // 24)
    page = min(page, page_count)
    return templates.TemplateResponse(request, "quick_search.html", {
        "options": {
            part: label_options(part, [r[part] for r in rows if part != "gpu" or gpu_key(r[part])])
            for part in ("cpu", "gpu", "brand")
        },
        "selected": {part: component_key(part, value) if value else ""
                     for part, value in (("cpu", cpu), ("gpu", gpu), ("brand", brand))},
        "cpu": cpu, "gpu": gpu, "brand": brand, "budget": budget, "invalid_budget": invalid_budget,
        "searched": selected, "rows": results[(page - 1) * 24:page * 24], "total": count,
        "stores": len({r["store"] for r in results}), "page": page, "page_count": page_count,
        "part_key": component_key,
    })


@router.get("/offers/{sku}")
def offer(
    request: Request, sku: str,
    ram: int | None = Query(None, ge=2, le=256),
    ssd: int | None = Query(None, ge=64, le=16000),
):
    rows = catalog()
    row = next((r for r in rows if r["sku"] == sku), None)
    if row is None:
        raise HTTPException(404, "Предложение не найдено")
    now = datetime.now(timezone.utc)
    selected = {"row": row, "total": int(row["price_rub"]), "parts": [], "install": 0, "source": None,
                "ram": int(row["ram_gb"]), "ssd": int(row["ssd_gb"])}
    upgrade_unavailable = False
    if ram is not None or ssd is not None:
        calculated = ranked_search([row], "", "", ram or selected["ram"], ssd or selected["ssd"],
                                   now=now)["results"]
        if calculated:
            selected = calculated[0]
        else:
            upgrade_unavailable = True
    evaluation = evaluate_offer(row, rows, selected, now)
    upgrade_links = []
    stock = {"ram": int(row["ram_gb"]), "ssd": int(row["ssd_gb"])}
    if not selected["parts"] and fresh(row.get("observed_at"), now):
        for label, target_ram, target_ssd in (
            ("ОЗУ до 32 ГБ", 32, stock["ssd"]),
            ("SSD до 1 ТБ", stock["ram"], 1000),
        ):
            if plan_for(row, stock, target_ram, target_ssd):
                upgrade_links.append((label, target_ram, target_ssd))
    series = observations(DATA / "history.sqlite3", row["store"], row["region"], sku)
    if not series:
        series = [(row["observed_at"], int(row["price_rub"]))]
    prices = [price for _, price in series]
    span = max(prices) - min(prices) or 1
    points = " ".join(f"{10 + 580 * i / max(1, len(prices)-1):.1f},{145 - 130 * (price-min(prices))/span:.1f}"
                      for i, price in enumerate(prices))
    latest = datetime.fromisoformat(series[-1][0])
    daily = {stamp[:10]: price for stamp, price in series
             if latest - timedelta(days=30) <= datetime.fromisoformat(stamp) < latest
             and stamp[:10] != series[-1][0][:10]}
    reference = median(daily.values()) if len(daily) >= 3 else None
    delta = round(100 * (int(row["price_rub"]) - reference) / reference, 1) if reference else None
    return templates.TemplateResponse(request, "offer.html", {
        "item": row, "compatibility": compatibility(row), "upgrade_links": upgrade_links, "selected": selected, "evaluation": evaluation, "upgrade_unavailable": upgrade_unavailable,
        "series": series, "points": points, "reference": reference, "delta": delta,
    })
