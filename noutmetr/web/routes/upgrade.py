from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Query, Request

from noutmetr.catalog.components import key, label_options
from noutmetr.catalog.repository import catalog
from noutmetr.catalog.upgrade_coverage import coverage_stats
from noutmetr.catalog.upgrade_search import cpu_options, ranked_search
from noutmetr.web.presentation import templates
from noutmetr.web.price_advice import card_query, config_for, estimate

router = APIRouter()


@router.get("/")
@router.get("/upgrade", include_in_schema=False)
def search_view(
    request: Request,
    cpu: str = Query("", max_length=100),
    gpu: str = Query("", max_length=100),
    brand: str = Query("", max_length=100),
    screen: str = Query("", max_length=6, pattern=r"^(?:[0-9]{1,2}(?:\.[0-9]{1,2})?)?$"),
    ram: int = Query(0, ge=0, le=256),
    ssd: int = Query(0, ge=0, le=16000),
    budget: str = Query("", max_length=7, pattern=r"^[0-9]*$"),
    find: bool = False,
    page: int = Query(1, ge=1),
):
    screen = float(screen or 0)
    budget = int(budget or 0)
    if (screen and not 9 <= screen <= 21) or budget > 2_000_000:
        raise HTTPException(422, "Проверьте диагональ и бюджет.")
    rows = catalog()
    cpu, gpu, brand = cpu.strip(), gpu.strip(), brand.strip()
    searched = find or bool(cpu or gpu or brand or screen or ram or ssd or budget)
    result = ranked_search(rows, cpu, gpu, ram, ssd, brand=brand, screen=screen or None,
                           budget=budget or None) if searched else None
    families, cpus = cpu_options(rows)
    full_config = None
    if searched and any(key("cpu", choice) == key("cpu", cpu) for choice in cpus):
        full_config = config_for({"cpu": cpu, "gpu": gpu, "brand": brand, "screen_in": str(screen)}, ram, ssd)
    model_price = estimate(full_config) if full_config else None
    page_size = 12
    count = len(result["results"]) if result else 0
    pages = max(1, (count + page_size - 1) // page_size)
    page = min(page, pages)
    items = result["results"][(page - 1) * page_size : page * page_size] if result else []
    for item in items:
        item["query"] = card_query(item)
    query = urlencode({"cpu": cpu, "gpu": gpu, "brand": brand, "screen": screen, "ram": ram, "ssd": ssd,
                       "budget": budget, "find": True})
    return templates.TemplateResponse(request, "upgrade.html", {
        "result": result, "items": items, "page": page, "pages": pages, "query": query,
        "cpu": cpu, "gpu": gpu, "ram": ram, "ssd": ssd, "brand": brand, "screen": screen,
        "budget": budget, "families": families, "cpus": cpus,
        "brands": label_options("brand", [r["brand"] for r in rows if r.get("brand")]),
        "gpus": label_options("gpu", [r["gpu"] for r in rows if r.get("gpu")]),
        "coverage": coverage_stats(rows), "model_price": model_price, "full_config": full_config is not None,
    })
