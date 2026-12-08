import re
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup
from noutmetr.sources.schema import FIELDS


BASE = "https://www.kns.ru"
CATALOG = BASE + "/catalog/noutbuki/"
FIELDS = ["observed_at", "store", "region", "sku", "name", "brand", "cpu", "gpu", "ram_gb", "ssd_gb", "screen_in", "family", "price_rub", "url"]


def parse(html, stamp):
    for item in BeautifulSoup(html, "html.parser").select('.goods-item[itemtype$="/Product"]'):
        def val(selector, attr=None):
            el = item.select_one(selector)
            return (el.get(attr, "") if attr else el.get_text(" ", strip=True)) if el else ""

        link = item.select_one("a.goods-name")
        if link is None:
            continue
        url = urljoin(BASE, link.get("href", ""))
        if urlsplit(url).netloc != "www.kns.ru" or not urlsplit(url).path.startswith("/product/"):
            continue
        sku = link.get("data-ga-id", "")
        if (not sku or val('meta[itemprop="priceCurrency"]', "content") != "RUB"
                or not val('[itemprop="availability"]', "href").endswith("/InStock")
                or not val('[itemprop="itemCondition"]', "content").endswith("/NewCondition")):
            continue
        price = val('meta[itemprop="price"]', "content")
        if not price.isdecimal() or not 5000 <= int(price) <= 2_000_000:
            continue
        name = re.sub(r"^Ноутбук\s+", "", val('[itemprop="name"]'), flags=re.I)
        spec = val('[itemprop="description"]')
        parts = [p.strip() for p in spec.split(",")]
        ram = re.search(r'(?:^|,)\s*(\d+)\s*(Mb|Gb|МБ|ГБ)\s*,', spec, re.I)
        disk = re.search(r'(\d+(?:\.\d+)?)\s*(Gb|Tb|ГБ|ТБ)\s*(?:[\w.-]+\s+){0,2}SSD\b', spec, re.I)
        screen = re.search(r'(\d+(?:[.,]\d+)?)\s*"', spec)
        if not name or not all((ram, disk, screen)) or not parts[0]:
            continue
        rg = int(ram[1]) // 1024 if ram[2].lower() in {"mb", "мб"} else int(ram[1])
        sg = int(float(disk[1]) * (1000 if disk[2].lower() in {"tb", "тб"} else 1))
        inch = float(screen[1].replace(",", "."))
        if not (2 <= rg <= 256 and 64 <= sg <= 16000 and 9 <= inch <= 21):
            continue
        gpu = next((re.sub(r'\s+\d+\s*(?:Mb|Gb)\b.*$', '', p, flags=re.I) for p in parts
                    if re.search(r'GeForce|Radeon|Graphics|Intel Arc|NVIDIA|RTX|GTX|Intel Iris', p, re.I)), "Не указана")
        words = name.split()
        family = " ".join(words[:min(3 if words[0].lower() in {"apple", "hp", "lenovo", "asus", "msi", "acer"} else 2, len(words))]).lower()
        yield dict(zip(FIELDS, [stamp, "KNS", "Москва", sku, name, words[0], parts[0], gpu, rg, sg, inch, family, int(price), url]))
