import json

from fastapi import APIRouter, HTTPException, Request

from noutmetr.catalog.components import LABELS, key as component_key, label_options, token
from noutmetr.catalog.matching import demo_configurations, search_offers
from noutmetr.catalog.repository import catalog
from noutmetr.config import DATA_DIR as DATA
from noutmetr.ml.inference import ModelUnavailable, artifact, prediction
from noutmetr.web.presentation import templates
from noutmetr.web.schemas import Laptop

router = APIRouter()


@router.get("/")
@router.get("/estimate")
def estimate(request: Request, sku: str = ""):
    rows = catalog()
    try:
        model_options = artifact()["options"]
    except ModelUnavailable:
        model_options = {}
    option_cast = {"brand": str, "cpu": str, "gpu": str, "ram_gb": int, "ssd_gb": int, "screen_in": float}
    options = {}
    for field, cast in option_cast.items():
        values = list(model_options.get(field, [])) + [cast(r[field]) for r in rows]
        options[field] = label_options(field, values) if field in LABELS else sorted(set(values))
    if not any(options.values()):
        options = {}
    sample = next((dict(r) for r in rows if r["sku"] == sku), {})
    for field, label in LABELS.items():
        if field in sample:
            label_key = component_key(field, sample[field])
            sample[field] = next((v for v in options[field] if token(v) == label_key), label(sample[field]))
    path = DATA / "metrics.json"
    return templates.TemplateResponse(request, "estimate.html", {
        "options": options, "sample": sample, "presets": demo_configurations(rows),
        "offers_count": len(rows), "stores_count": len({r["store"] for r in rows}),
        "metrics": json.loads(path.read_text(encoding="utf-8")) if path.exists() else {},
    })


@router.post("/api/predict")
def predict(config: Laptop):
    try:
        return {"price_rub": prediction(config.model_dump(exclude={"budget"}))}
    except ModelUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc


@router.post("/api/match")
def match_offers(config: Laptop):
    try:
        estimate_rub = prediction(config.model_dump(exclude={"budget"}))
    except ModelUnavailable:
        estimate_rub = None
    return {"prediction_rub": estimate_rub, **search_offers(catalog(), config.model_dump())}


@router.post("/match")
def match_view(config: Laptop, request: Request):
    result = match_offers(config)
    return templates.TemplateResponse(request, "results.html", result)
