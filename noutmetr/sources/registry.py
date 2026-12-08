from collections.abc import Callable, Iterable
from dataclasses import dataclass
from urllib.parse import urlsplit

from noutmetr.sources.adapters import extra_shops, kns, regard, xcom


@dataclass(frozen=True)
class Source:
    label: str
    catalog_url: str
    page_suffix: str
    pages: int
    parse: Callable[[str, str], Iterable[dict]]

    @property
    def origin(self):
        parts = urlsplit(self.catalog_url)
        return f"{parts.scheme}://{parts.netloc}"

    def url(self, page):
        return self.catalog_url if page == 1 else self.catalog_url + self.page_suffix.format(page=page)


SOURCES = {
    "KNS": Source("KNS", kns.CATALOG, "page{page}/", 26, kns.parse),
    "regard": Source("Регард", regard.CATALOG, "?page={page}", 10, regard.parse),
    "xcom": Source("XCOM-SHOP", xcom.CATALOG, "?catalog=page-{page}", 13, xcom.parse),
    "softline": Source("Softline", extra_shops.SOFT + "/computers/notebook/", "?page={page}", 7, extra_shops.softline),
    "oldi": Source("OLDI", extra_shops.OLDI + "/catalog/noutbuk/", "page-{page}/", 12, extra_shops.oldi),
    "bigcomp": Source("BigComp", "https://www.bigcomp.ru/noutbuki/", "?page={page}", 6, extra_shops.bigcomp),
    "arena": Source("PC Arena", "https://pc-arena.ru/catalog/brendovye-tovary/noutbuki/", "?PAGEN_1={page}", 8, extra_shops.arena),
}

STORE_KEYS = {key: source.label for key, source in SOURCES.items()}
DEFAULT_PAGES = {key: source.pages for key, source in SOURCES.items()}
