import argparse
import csv
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from filelock import FileLock
from protego import Protego

from noutmetr.catalog.history import save_history
from noutmetr.config import DATA_DIR
from noutmetr.sources.registry import SOURCES, STORE_KEYS
from noutmetr.sources.schema import FIELDS

AGENT = "LaptopPriceStudy/1.0"


def run(pages, output, source_key="KNS", minimum_rows=1):
    source = SOURCES[source_key]
    store = source.label
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows = {}
    with httpx.Client(headers={"User-Agent": AGENT}, timeout=20) as client:
        robots = client.get(source.origin + "/robots.txt")
        robots.raise_for_status()
        rules = Protego.parse(robots.text)
        for i in range(1, pages + 1):
            url = source.url(i)
            if not rules.can_fetch(url, AGENT):
                raise ValueError(f"Страница закрыта в robots.txt: {url}")
            response = client.get(url)
            if i > 1 and response.status_code == 404:
                break
            response.raise_for_status()
            batch = list(source.parse(response.text, stamp))
            new = [row for row in batch if row["sku"] not in rows]
            if not new:
                break
            for row in new:
                rows[row["sku"]] = row
            print(f"Страница {i}: +{len(new)}, всего {len(rows)}", flush=True)
            if i < pages:
                time.sleep(1)
    if len(rows) < minimum_rows:
        raise ValueError("Слишком мало валидных предложений, CSV не изменён.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(str(output) + ".lock", timeout=45):
        old = {}
        if output.exists():
            with output.open(encoding="utf-8-sig", newline="") as file:
                old = {row["sku"]: row for row in csv.DictReader(file) if row["store"] != store}
        combined = {**old, **rows}
        canonical = {row["brand"].casefold(): row["brand"] for row in old.values()}
        for row in combined.values():
            row["brand"] = canonical.setdefault(row["brand"].casefold(), row["brand"])
        tmp = output.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(combined.values())
        save_history(output.parent / "history.sqlite3", rows.values())
        tmp.replace(output)
    return len(rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--pages", type=int, default=12, choices=range(1, 61), metavar="1..60")
    p.add_argument("--output", type=Path, default=DATA_DIR / "laptops_ru.csv")
    p.add_argument("--store", choices=STORE_KEYS, default="KNS")
    args = p.parse_args()
    print(f"В CSV сохранено строк: {run(args.pages, args.output, args.store)}")
