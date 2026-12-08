import json
import re
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

BASE = "https://www.regard.ru"
CATALOG = BASE + "/catalog/1127/noutbuki"


def parse(html, stamp):
    soup = BeautifulSoup(html, "html.parser")
    for script in soup.select('script[type="application/ld+json"]'):
        try:
            data = json.loads(script.get_text())
        except ValueError:
            continue
        if not isinstance(data, dict) or data.get("@type") != "OfferCatalog":
            continue
        for item in data.get("itemListElement", []):
            url = item.get("url", "")
            parsed = urlsplit(url)
            sku = re.match(r"/product/(\d+)/", parsed.path)
            price = item.get("price")
            if (parsed.scheme != "https" or parsed.netloc != "www.regard.ru" or not sku
                    or type(price) is not int or not 5000 <= price <= 2_000_000
                    or item.get("priceCurrency") != "RUB"
                    or not item.get("availability", "").endswith("/InStock")):
                continue
            name = re.sub(r"^Ноутбук\s+", "", item.get("name", ""), flags=re.I)
            if not name or re.search(r'уценк|восстановлен|витрин|б/у', name, re.I):
                continue
            spec = item.get("description", "")
            ram = re.search(r'(\d+)\s*ГБ\s+(?:LP)?DDR', spec, re.I)
            disk = re.search(r'(\d+(?:[.,]\d+)?)\s*(ГБ|ТБ)\s+SSD\b', spec, re.I)
            screen = re.search(r'(\d+(?:[.,]\d+)?)\s*"', spec)
            parts = [p.strip() for p in spec.split(",")]
            cpu = next((p for p in parts if re.match(r'(?:Intel|AMD|Apple|Qualcomm|Snapdragon|MediaTek)\b', p, re.I)
                        and not re.search('Radeon|Graphics|Intel Arc', p, re.I)), "")
            if not all((ram, disk, screen, cpu)):
                continue
            rg = int(ram[1])
            sg = int(float(disk[1].replace(",", ".")) * (1000 if disk[2].upper() == "ТБ" else 1))
            inch = float(screen[1].replace(",", "."))
            if not (2 <= rg <= 256 and 64 <= sg <= 16000 and 9 <= inch <= 21):
                continue
            gpu = next((re.sub(r'\s+\d+\s*(?:МБ|ГБ)\b.*$', '', p, flags=re.I) for p in parts
                        if re.search(r'GeForce|Radeon|Graphics|Intel Arc|NVIDIA|RTX|GTX|Intel Iris', p, re.I)), "Не указана")
            words = name.split()
            yield dict(observed_at=stamp, store="Регард", region="Москва", sku="regard-" + sku[1],
                       name=name, brand=words[0], cpu=cpu, gpu=gpu, ram_gb=rg, ssd_gb=sg,
                       screen_in=inch, family=" ".join(words[:3]).lower(), price_rub=price, url=url)
