import unittest

from noutmetr.sources.registry import DEFAULT_PAGES, STORE_KEYS
from noutmetr.sources.adapters.extra_shops import bigcomp, arena
from noutmetr.catalog.repository import catalog


STAMP = "2026-12-08T11:00:00+00:00"


class SourcesTest(unittest.TestCase):
    def test_bigcomp_requires_stock_and_normalizes_specs(self):
        html = """
        <div class="products-list_item">
        <div class="products-list_item-name"><a href="/noutbuki/test/">Ноутбук Lenovo Test</a></div>
        <div class="products-list_item-price"><span class="price">72 100 ₽</span></div>
        <div class="product-list_item-sku">Артикул: ABC, 123</div>
        <div class="product-line-stock">В наличии</div>
        <div class="products-list_item-desc">
          Экран: 15.6 "; Процессор: Intel Core i5 12450H 2 ГГц;
          Графический процессор: NVIDIA GeForce RTX 4050 для ноутбуков - 6 ГБ;
          Оперативная память: 16 ГБ; Диск: SSD 512 ГБ;
        </div></div>
        """
        row, = bigcomp(html, STAMP)
        self.assertEqual((row["sku"], row["price_rub"], row["cpu"], row["gpu"]),
                         ("big-123", 72100, "Intel Core i5 12450H", "NVIDIA GeForce RTX 4050"))
        self.assertEqual(list(bigcomp(html.replace("В наличии", "Под заказ"), STAMP)), [])

    def test_arena_does_not_read_video_memory_as_ram(self):
        html = """
        <table class="list_item" id="bx_12_345">
          <tr><td><div class="desc_name"><a href="/catalog/test.html">Игровой ноутбук MSI Test</a></div>
          <div class="item-stock">Есть в наличии</div>
          <div class="preview_text">16.0" 1920х1200, Intel Core i7 13620H, 32 ГБ DDR5,
               SSD 1 ТБ, NVIDIA GeForce RTX 4050 6 ГБ</div>
          <div class="price"><span class="price_value">88 300</span><span class="price_currency">руб.</span></div></td></tr>
        </table>
        """
        row, = arena(html, STAMP)
        self.assertEqual((row["sku"],row["ram_gb"],row["ssd_gb"]),("arena-345",32,1000))

    def test_fixture_sources_match_celery(self):
        self.assertEqual(set(DEFAULT_PAGES), set(STORE_KEYS))
        self.assertEqual({r["store"] for r in catalog()}, set(STORE_KEYS.values()))
