import json

from fastapi import APIRouter

from noutmetr.catalog.repository import catalog
from noutmetr.config import DATA_DIR as DATA

router = APIRouter()


@router.get("/api/freshness")
def freshness():
    shops = {}
    for row in catalog():
        store, stamp = row["store"], row["observed_at"]
        if store not in shops:
            shops[store] = {"observed_at": stamp, "offers": 0}
        shops[store]["observed_at"] = max(stamp, shops[store]["observed_at"])
        shops[store]["offers"] += 1
    model_stats = DATA / "metrics.json"
    job_stats = DATA / "refresh_status.json"
    return {"stores": shops,
            "model_trained_at": json.loads(model_stats.read_text(encoding="utf-8")).get("trained_at") if model_stats.exists() else None,
            "last_refresh": json.loads(job_stats.read_text(encoding="utf-8")) if job_stats.exists() else None}
