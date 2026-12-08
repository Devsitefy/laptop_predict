from collections import Counter
from functools import lru_cache
from statistics import median

import joblib
import pandas as pd

from noutmetr.catalog.components import LABELS, brand_label, key as component_key
from noutmetr.catalog.matching import cpu_key, gpu_key
from noutmetr.catalog.repository import catalog
from noutmetr.config import DATA_DIR as DATA
from noutmetr.ml.features import predict_prices


class ModelUnavailable(RuntimeError):
    pass


@lru_cache(maxsize=2)
def load_model(mtime):
    return joblib.load(DATA / "model.joblib")


def artifact():
    try:
        return load_model((DATA / "model.joblib").stat().st_mtime_ns)
    except FileNotFoundError:
        raise ModelUnavailable("Модель ещё не обучена.") from None


def prediction(inputs):
    model = artifact()
    inputs = dict(inputs)
    options = model["options"]
    rows = catalog()
    frequencies = {f: Counter(r[f] for r in rows) for f in LABELS}

    def resolve(field, value):
        candidates = [v for v in options[field] if component_key(field, v) == component_key(field, value)]
        return min(candidates, key=lambda v: (-frequencies[field][v], v.casefold(), v), default=None)

    if inputs["ssd_gb"] not in options["ssd_gb"]:
        equivalents = {1000: 1024, 1024: 1000, 2000: 2048, 2048: 2000}
        equivalent = equivalents.get(inputs["ssd_gb"])
        if equivalent in options["ssd_gb"]:
            inputs["ssd_gb"] = equivalent

    for field in ("ram_gb", "ssd_gb", "screen_in"):
        if inputs[field] not in options[field]:
            return None
    for field in ("cpu", "gpu"):
        known = resolve(field, inputs[field])
        if known is None:
            return None
        inputs[field] = known
    if inputs["brand"]:
        brands = [resolve("brand", inputs["brand"])]
    else:
        brand_labels = {brand_label(r["brand"]) for r in rows
                        if cpu_key(r["cpu"]) == cpu_key(inputs["cpu"])
                        and gpu_key(r["gpu"]) == gpu_key(inputs["gpu"])}
        brands = sorted({b for label in brand_labels if (b := resolve("brand", label))})
    brands = [b for b in brands if b is not None]
    if not brands:
        return None
    predicted = predict_prices(model, pd.DataFrame([{**inputs, "brand": b} for b in brands]))
    return int(round(median(predicted) / 100) * 100)
