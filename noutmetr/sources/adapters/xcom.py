import json
import re
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

BASE = "https://www.xcom-shop.ru"
CATALOG = BASE + "/catalog/kompyutery_i_noytbyki/noytbyki/"


def parse(html, stamp):
    for item in BeautifulSoup(html, "html.parser").select(".catalog_item[data-dl-product]"):
        a = item.select_one("a.catalog_item__name")
        p = item.select_one(".catalog_item__new_price")
        stock = item.select_one(".stock-indicator__label")
        if not (a and p and stock and "В наличии" in stock.get_text(" ", strip=True)):
            continue
        url = urljoin(BASE, a.get("href", ""))
        if urlsplit(url).netloc != "www.xcom-shop.ru" or not urlsplit(url).path.endswith(".html"):
            continue
        try:
            raw = json.loads(item["data-dl-product"])
            sku = str(raw["id"])
        except (ValueError, KeyError, TypeError):
            continue
        name = re.sub(r"^Ноутбук\s+", "", a.get_text(" ", strip=True), flags=re.I)
        if not sku.isdecimal() or not name or re.search(r"уценк|восстановлен|витрин|б/у", name, re.I):
            continue
        price = p.get_text(" ", strip=True)
        if not re.fullmatch(r"[\d\s]+₽", price):
            continue
        price = int(re.sub(r"\D", "", price))
        features = {}
        for spec in item.select(".catalog_item__description-item"):
            k, _, v = spec.get_text(" ", strip=True).partition(":")
            features[k.casefold()] = " ".join(v.strip().rstrip(";").split())
        cpu = re.sub(r"\s+[\d.,]+\s*ГГц.*$", "", features.get("процессор", ""), flags=re.I)
        gpu = features.get("видеокарта", "Не указана")
        ram = re.search(r"(\d+)\s*ГБ", features.get("оперативная память", ""), re.I)
        ssd = re.search(r"(\d+(?:[.,]\d+)?)\s*(ГБ|ТБ)", features.get("объем ssd", ""), re.I)
        screen = re.search(r'(\d+(?:[.,]\d+)?)\s*"', features.get("диагональ/разрешение", ""))
        if not all((cpu, ram, ssd, screen)) or not 5000 <= price <= 2_000_000:
            continue
        rg = int(ram[1])
        sg = int(float(ssd[1].replace(",", ".")) * (1000 if ssd[2].upper() == "ТБ" else 1))
        inch = float(screen[1].replace(",", "."))
        if not (2 <= rg <= 256 and 64 <= sg <= 16000 and 9 <= inch <= 21):
            continue
        words = name.split()
        yield dict(observed_at=stamp, store="XCOM-SHOP", region="Москва", sku="xcom-" + sku,
                   name=name, brand=words[0], cpu=cpu, gpu=gpu, ram_gb=rg, ssd_gb=sg,
                   screen_in=inch, family=" ".join(words[:3]).lower(), price_rub=price, url=url)
