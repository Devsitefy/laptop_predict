import json
from urllib.parse import urlencode

from pydantic import ValidationError

from noutmetr.catalog.components import key
from noutmetr.catalog.upgrade import fresh
from noutmetr.catalog.upgrade_search import ranked_search
from noutmetr.config import DATA_DIR
from noutmetr.ml.inference import ModelUnavailable, prediction
from noutmetr.web.schemas import Laptop


def config_for(row, ram, ssd):
    raw = {name: row.get(name) for name in ("brand", "cpu", "gpu", "screen_in")}
    if any(not isinstance(raw[field], str) or raw[field].strip().casefold() in
           {"", "не указана", "не указано", "неизвестно", "unknown", "none", "-"}
           for field in ("brand", "cpu", "gpu")):
        return None
    try:
        return Laptop(**raw, ram_gb=ram, ssd_gb=ssd).model_dump(exclude={"budget"})
    except ValidationError:
        return None


def estimate(config):
    if config is None:
        return None
    try:
        return prediction(config)
    except ModelUnavailable:
        return None


def card_query(item):
    return urlencode({"ram": item["ram"], "ssd": item["ssd"]}) if item["parts"] else ""


def typical_error(total):
    try:
        metrics = json.loads((DATA_DIR / "metrics.json").read_text(encoding="utf-8"))
        field = "mae_under_100k_rub" if total <= 100_000 else "mae_rub"
        return max(1, round(float(metrics[field])))
    except (OSError, ValueError, TypeError, KeyError, OverflowError):
        return None


def evaluate_offer(row, rows, selected, now):
    price = selected["total"]
    ram, ssd = selected["ram"], selected["ssd"]
    config = config_for(row, ram, ssd)
    model_price = estimate(config)
    error = typical_error(price) if model_price is not None else None
    alternatives = []
    if config:
        eligible = [
            other for other in rows
            if other["sku"] != row["sku"]
            and key("cpu", other.get("cpu", "")) == key("cpu", config["cpu"])
            and key("gpu", other.get("gpu", "")) == key("gpu", config["gpu"])
            and config_for(other, ram, ssd) is not None
            and float(other["screen_in"]) == config["screen_in"]
        ]
        alternatives = ranked_search(eligible, config["cpu"], config["gpu"], ram, ssd, now=now)["results"]
    cheaper = next((item for item in alternatives if item["total"] < price), None)
    if cheaper:
        cheaper["query"] = card_query(cheaper)
        cheaper["saving"] = price - cheaper["total"]

    if not fresh(row.get("observed_at"), now):
        cheaper = None
        advice = "Цена этой карточки устарела. Сначала проверьте актуальную цену в магазине."
    elif cheaper:
        advice = "Есть дешевле в каталоге. Процессор, видеокарта и диагональ те же, ОЗУ и SSD не меньше."
    elif config is None:
        advice = "В карточке не хватает характеристик, чтобы оценить цену и подобрать сопоставимый вариант."
    elif model_price is None:
        advice = "Более дешёвого сопоставимого варианта не нашлось. Модель не может уверенно оценить эту конфигурацию."
    elif error is not None and abs(price - model_price) > 2 * error:
        advice = "Прогноз сильно расходится с ценой предложения. Это не доказательство скидки или переплаты; проверьте цену, комплектацию и условия у продавца."
    elif error is not None and price - model_price > error:
        advice = "Я бы не спешил: цена заметно выше оценки модели. Более дешёвого сопоставимого предложения пока нет."
    elif error is not None and model_price - price > error:
        advice = "Можно рассмотреть: цена ниже оценки модели, а более дешёвого сопоставимого варианта в каталоге нет."
    else:
        advice = "Можно рассмотреть: более дешёвого сопоставимого предложения не нашлось, а прогноз не даёт оснований уверенно говорить о переплате."
    return {"model_price": model_price, "model_error": error, "cheaper": cheaper, "advice": advice}
