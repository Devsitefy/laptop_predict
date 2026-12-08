import json
import logging
import os
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from celery import Celery
from celery.schedules import crontab
from filelock import FileLock, Timeout

from noutmetr.catalog.repository import catalog
from noutmetr.config import DATA_DIR as DATA
from noutmetr.sources.collect import run
from noutmetr.sources.registry import DEFAULT_PAGES, STORE_KEYS
from noutmetr.ml.train import train

LOG = logging.getLogger(__name__)
BROKER = os.environ.get("CELERY_BROKER_URL", "redis://127.0.0.1:6379/0")
HOUR = int(os.environ.get("LAPTOP_REFRESH_HOUR", "6"))
MINUTE = int(os.environ.get("LAPTOP_REFRESH_MINUTE", "0"))
QUEUE = "laptop-prices"

app = Celery("noutmetr", broker=BROKER)
app.conf.update(
    timezone="Europe/Moscow",
    enable_utc=True,
    task_default_queue=QUEUE,
    task_serializer="json",
    accept_content=["json"],
    task_ignore_result=True,
    broker_connection_retry_on_startup=True,
    worker_prefetch_multiplier=1,
    task_soft_time_limit=1500,
    task_time_limit=1560,
    beat_schedule={
        "daily-prices-and-model": {
            "task": "noutmetr.refresh_and_train",
            "schedule": crontab(hour=HOUR, minute=MINUTE),
            "options": {"expires": 4 * 60 * 60},
        },
    },
)


def utcnow():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write_json(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def promotion_reason(report):
    if report["test_rows"] < 100 or report["under_100k_rows"] < 30:
        return "Недостаточно предложений в контрольной выборке."
    if report["mae_rub"] > 30_000 or report["mae_under_100k_rub"] > 15_000:
        return "Ошибка кандидата выше допустимого порога."
    comparison = report["holdout"]
    if report["mae_rub"] >= comparison["median"]["mae_rub"]:
        return "Кандидат не лучше медианного прогноза."
    if report["mae_rub"] > comparison["random_forest"]["mae_rub"] or (
        report["mae_under_100k_rub"] > comparison["random_forest"]["mae_under_100k_rub"]
    ):
        return "Кандидат хуже контрольного Random Forest на тех же данных."
    return None


def refresh(stores):
    DATA.mkdir(parents=True, exist_ok=True)
    state = {"started_at": utcnow(), "stores": {}, "model": "kept"}
    output = DATA / "laptops_ru.csv"
    previous = Counter(r["store"] for r in catalog(output))
    for key in stores:
        label = STORE_KEYS[key]
        try:
            count = run(DEFAULT_PAGES[key], output, key, minimum_rows=max(8, int(.7 * previous[label])))
            state["stores"][key] = {"status": "ok", "rows": count}
        except Exception as exc:
            LOG.exception("Не удалось обновить %s; сохранён предыдущий срез", label)
            state["stores"][key] = {"status": "failed", "error": type(exc).__name__}

    good = set(stores) == set(STORE_KEYS) and all(v["status"] == "ok" for v in state["stores"].values())
    if not good:
        state["reason"] = "Не все источники обновились; модель оставлена прежней."
    else:
        try:
            with FileLock(str(output) + ".lock", timeout=45), tempfile.TemporaryDirectory(dir=DATA) as stage:
                candidate = Path(stage)
                report = train(output, candidate, include_catboost=False)
                why = promotion_reason(report)
                if why:
                    state["reason"] = why
                    state["candidate_mae_rub"] = report["mae_rub"]
                else:
                    report["trained_at"] = utcnow()
                    (candidate / "model.joblib").replace(DATA / "model.joblib")
                    write_json(DATA / "metrics.json", report)
                    state["model"] = "promoted"
                    state["candidate_mae_rub"] = report["mae_rub"]
        except Exception as exc:
            LOG.exception("Обучение не завершилось")
            state["reason"] = f"Обучение не завершилось: {type(exc).__name__}."
    state["finished_at"] = utcnow()
    write_json(DATA / "refresh_status.json", state)
    return state


@app.task(name="noutmetr.refresh_and_train")
def refresh_and_train(stores=None):
    requested = list(STORE_KEYS) if stores is None else list(dict.fromkeys(stores))
    if not requested or any(key not in STORE_KEYS for key in requested):
        raise ValueError("Неизвестный каталог.")
    DATA.mkdir(parents=True, exist_ok=True)
    try:
        with FileLock(str(DATA / "refresh.lock"), timeout=0):
            return refresh(requested)
    except Timeout:
        LOG.warning("Обновление уже выполняется, второй запуск пропущен")
        return {"skipped": "already_running"}
