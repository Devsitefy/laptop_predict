import re
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

SOFT = "https://store.softline.ru"
OLDI = "https://www.oldi.ru"
CAP = r"(\d+(?:[.,]\d+)?)\s*(ГБ|ТБ|GB|TB)"
CPU = re.compile(r"(?:Intel\s+Core\s+(?:Ultra\s+)?(?:i?[3579]\s*[- ]?\s*)?\d{3,5}[A-Z]{0,3}|"
                 r"AMD\s+Ryzen\s+(?:AI\s+)?[3579]\s+(?:PRO\s+)?\d{3,5}[A-Z]{0,4}|"
                 r"Apple\s+M\d(?:\s+(?:Pro|Max|Ultra))?|Intel\s+(?:Processor\s+)?N\d{2,4}|"
                 r"Intel\s+Celeron\s+N\d{3,5})\b", re.I)
GPU = re.compile(r"(?:NVIDIA\s+)?GeForce\s+(?:RTX|GTX|MX)\s*\d{3,4}(?:\s*Ti)?|"
                 r"(?:AMD\s+)?Radeon\s+(?:RX\s*)?\d{3,4}[MS]?(?:\s*XT)?|"
                 r"AMD\s+Radeon\s+Graphics|(?:Intel\s+)?Iris\s+Xe(?:\s+Graphics)?|"
                 r"Intel\s+(?:UHD\s+Graphics|Arc(?:\s+Graphics|\s+\d{3}V)?|Graphics)", re.I)


def gb(match):
    return int(float(match[1].replace(",", ".")) * (1000 if match[2].casefold() in {"тб", "tb"} else 1))


def output(store, prefix, stamp, sku, name, url, price, cpu, gpu, ram, ssd, screen):
    name = re.sub(r"^(?:(?:игровой\s+)?ноутбук(?:-трансформер)?|ультрабук)\s+", "", name, flags=re.I)
    if not name or not sku or not cpu or not gpu or not 5000 <= price <= 2_000_000:
        return
    if re.search(r"уценк|восстановлен|витрин|б/у", name, re.I):
        return
    if not (2 <= ram <= 256 and 64 <= ssd <= 16000 and 9 <= screen <= 21):
        return
    brand = name.split()[0]
    return dict(observed_at=stamp, store=store, region="Москва", sku=prefix + sku,
                name=name, brand=brand, cpu=cpu, gpu=gpu, ram_gb=ram, ssd_gb=ssd, screen_in=screen,
                family=" ".join(name.split()[:3]).lower(), price_rub=price, url=url)


def softline(html, stamp):
    for item in BeautifulSoup(html, "html.parser").select(".b-product-item__box"):
        a = item.select_one("a.b-product-item__description")
        p = item.select_one(".b-product-item__current-price")
        d = item.select_one(".b-product-item__specs")
        stock = item.select_one(".b-product-item__in-stock")
        if not (a and p and d and stock and "В наличии" in stock.get_text(" ", strip=True)):
            continue
        url = urljoin(SOFT, a.get("href", ""))
        path = urlsplit(url)
        sku = a.get("data-product_id", "")
        value = p.get_text(" ", strip=True)
        if path.netloc != "store.softline.ru" or not sku.isdecimal() or not re.fullmatch(r"[\d\s]+₽", value):
            continue
        parts = [v.strip() for v in d.get_text(" ", strip=True).split("•")]
        if len(parts) < 6:
            continue
        screen = re.search(r'(\d+(?:[.,]\d+)?)\s*(?:in|")', parts[0], re.I)
        ram = re.search(CAP, parts[3], re.I)
        ssd = re.search(CAP, parts[4], re.I)
        if not all((screen, ram, ssd)) or "SSD" not in parts[4].upper():
            continue
        cpu = re.sub(r"\s*\([^)]*\)\s*$", "", parts[2])
        gpu = re.sub(r"\s+\d+\s*(?:ГБ|GB)\b.*$", "", parts[5], flags=re.I)
        if not re.search(r"Intel|AMD|Apple|Ryzen|Snapdragon|Core", cpu, re.I) or not re.search(
            r"Graphics|Radeon|GeForce|RTX|GTX|Iris|Arc|Apple|Adreno", gpu, re.I):
            continue
        row = output("Softline", "soft-", stamp, sku, a.get_text(" ", strip=True), url,
                     int(re.sub(r"\D", "", value)), cpu, gpu, gb(ram), gb(ssd), float(screen[1].replace(",", ".")))
        if row:
            yield row


def oldi(html, stamp):
    for item in BeautifulSoup(html, "html.parser").select(".product-item[data-product-id]"):
        a = item.select_one("a.title")
        p = item.select_one(".price-block .price")
        if not (a and p and item.select_one(".buy-block .add-to-cart")):
            continue
        url = urljoin(OLDI, a.get("href", ""))
        path = urlsplit(url)
        sku = item.get("data-product-id", "")
        if path.netloc != "www.oldi.ru" or path.path != f"/catalog/element/{sku}/" or not sku.isdecimal():
            continue
        value = p.get_text(" ", strip=True)
        if not re.fullmatch(r"[\d\s]+[cс₽]", value):
            continue
        name = a.get_text(" ", strip=True)
        cpu, gpu = CPU.search(name), GPU.search(name)
        screen = re.search(r'(\d+(?:[.,]\d+)?)\s*["″]', name)
        disk = re.search(r"\bSSD\s*" + CAP, name, re.I)
        if not all((cpu, gpu, screen, disk)):
            continue
        possible_ram = list(re.finditer(CAP, name[:disk.start()] + " " + name[disk.end():gpu.start()] if gpu.start() > disk.end() else name[:disk.start()], re.I))
        likely_ram = {gb(m) for m in possible_ram if gb(m) in {4, 8, 12, 16, 24, 32, 36, 48, 64, 96, 128}}
        if len(likely_ram) != 1:
            continue
        row = output("OLDI", "oldi-", stamp, sku, name, url, int(re.sub(r"\D", "", value)),
                     cpu[0], gpu[0], likely_ram.pop(), gb(disk), float(screen[1].replace(",", ".")))
        if row:
            yield row


def bigcomp(html, stamp):
    base = "https://www.bigcomp.ru"
    for item in BeautifulSoup(html, "html.parser").select(".products-list_item"):
        a = item.select_one(".products-list_item-name a")
        p = item.select_one(".products-list_item-price .price")
        stock = item.select_one(".product-line-stock")
        article = item.select_one(".product-list_item-sku")
        d = item.select_one(".products-list_item-desc")
        if not (a and p and stock and article and d) or stock.get_text(" ", strip=True) != "В наличии":
            continue
        sku = re.search(r",\s*(\d+)\s*$", article.get_text(" ", strip=True))
        url = urljoin(base, a.get("href", ""))
        path = urlsplit(url)
        value = p.get_text(" ", strip=True)
        if path.netloc != "www.bigcomp.ru" or not path.path.startswith("/noutbuki/") or not sku or not re.fullmatch(r"[\d\s]+₽", value):
            continue
        desc = d.get_text(" ", strip=True)
        cpu = re.search(r"Процессор:\s*(.*?)\s+\d+(?:[.,]\d+)?\s*ГГц", desc, re.I)
        gpu = re.search(r"Графический процессор:\s*([^;]+)", desc, re.I)
        screen = re.search(r'Экран:\s*(\d+(?:[.,]\d+)?)\s*["″]', desc, re.I)
        ram = re.search(r"Оперативная память:\s*" + CAP, desc, re.I)
        ssd = re.search(r"Диск:\s*SSD\s*" + CAP, desc, re.I)
        if not all((cpu, gpu, screen, ram, ssd)):
            continue
        gpu_name = re.sub(r"\s+для ноутбуков.*$|\s*[-–]\s*\d+\s*(?:ГБ|GB).*", "", gpu[1], flags=re.I)
        name = re.sub(r"^Ноутбук\s+игровой\s+", "", a.get_text(" ", strip=True), flags=re.I)
        row = output("BigComp", "big-", stamp, sku[1], name, url, int(re.sub(r"\D", "", value)),
                     cpu[1], gpu_name, gb(ram), gb(ssd), float(screen[1].replace(",", ".")))
        if row:
            yield row


def arena(html, stamp):
    base = "https://pc-arena.ru"
    for item in BeautifulSoup(html, "html.parser").select("table.list_item[id]"):
        a = item.select_one(".desc_name a")
        p = item.select_one(".price .price_value")
        curr = item.select_one(".price .price_currency")
        stock = item.select_one(".item-stock")
        d = item.select_one(".preview_text")
        if not all((a,p,curr,stock,d)) or stock.get_text(" ", strip=True) != "Есть в наличии":
            continue
        if curr.get_text(strip=True) not in {"руб.", "₽"}:
            continue
        url = urljoin(base, a.get("href", ""))
        path = urlsplit(url)
        sku = item["id"].rsplit("_",1)[-1]
        value = p.get_text(" ", strip=True)
        if path.netloc != "pc-arena.ru" or not path.path.startswith("/catalog/") or not sku.isdecimal() or not re.fullmatch(r"[\d\s]+", value):
            continue
        desc = d.get_text(" ", strip=True)
        cpu, gpu = CPU.search(desc), GPU.search(desc)
        screen = re.search(r'(\d+(?:[.,]\d+)?)\s*["″]', desc)
        ram = re.search(CAP + r"\s*(?:LP)?DDR", desc, re.I)
        ssd = re.search(r"\bSSD\s*" + CAP, desc, re.I)
        if not all((cpu,gpu,screen,ram,ssd)):
            continue
        row = output("PC Arena", "arena-", stamp, sku, a.get_text(" ", strip=True), url, int(re.sub(r"\D","",value)),
                     cpu[0],gpu[0],gb(ram),gb(ssd),float(screen[1].replace(",",".")))
        if row:
            yield row
