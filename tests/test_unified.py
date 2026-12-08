import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient

from noutmetr.web.app import app

NOW = datetime.now(timezone.utc).isoformat()


def row(**overrides):
    return {
        "sku": "demo", "name": "Lenovo V15 G5 IRL, 83HF00JGUS", "brand": "Lenovo",
        "cpu": "Intel Core i7 13620H", "gpu": "Intel UHD Graphics", "ram_gb": "16",
        "ssd_gb": "512", "screen_in": "15.6", "price_rub": "67000", "store": "Test",
        "region": "Москва", "observed_at": NOW, "url": "https://example.com/laptop",
    } | overrides


class UnifiedTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_partial_search_filters_and_does_not_run_ml(self):
        rows = [row(), row(sku="factory", name="Factory laptop", ram_gb="32", price_rub="96000")]
        with patch("noutmetr.web.routes.upgrade.catalog", return_value=rows), patch(
            "noutmetr.web.routes.upgrade.estimate"
        ) as forecast:
            response = self.client.get("/?cpu=i7&ram=32&ssd=512&budget=&screen=")
            self.assertEqual(response.status_code, 200)
            self.assertIn('href="/offers/demo?ram=32&amp;ssd=512"', response.text)
            self.assertIn("8\xa0500", response.text)
            self.assertNotIn("Оценка заданной конфигурации", response.text)
            forecast.assert_not_called()
            self.assertNotIn('<nav><a href="/search">', response.text)
            empty = self.client.get("/?find=true&cpu=&ram=0&ssd=0&budget=&screen=")
            self.assertEqual(empty.status_code, 200)

    def test_exact_complete_search_can_call_ml(self):
        with patch("noutmetr.web.routes.upgrade.catalog", return_value=[row()]), patch(
            "noutmetr.web.routes.upgrade.estimate", return_value=91000
        ) as forecast:
            response = self.client.get("/", params={
                "cpu": "i7-13620H", "gpu": "Intel UHD Graphics", "brand": "Lenovo",
                "ram": 32, "ssd": 512, "screen": "15.6",
            })
            self.assertEqual(response.status_code, 200)
            self.assertIn("Оценка заданной конфигурации", response.text)
            self.assertEqual(forecast.call_args.args[0]["ram_gb"], 32)

    def test_upgrade_card_uses_final_specs_and_comparable_offer(self):
        rows = [
            row(), row(sku="cheaper", name="Cheaper comparable", ram_gb="32", price_rub="80000"),
            row(sku="different", name="Different GPU", ram_gb="32", price_rub="20000", gpu="RTX 3050"),
        ]
        with patch("noutmetr.web.routes.catalog.catalog", return_value=rows), patch(
            "noutmetr.web.price_advice.prediction", return_value=89500
        ) as forecast:
            response = self.client.get("/offers/demo?ram=32&ssd=512")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(forecast.call_args.args[0]["ram_gb"], 32)
            self.assertIn("87 500 ₽", response.text)
            self.assertIn("89 500 ₽", response.text)
            self.assertIn('href="/offers/cheaper"', response.text)
            self.assertNotIn('href="/offers/different"', response.text)
            response = self.client.get("/offers/demo")
            self.assertEqual(forecast.call_args.args[0]["ram_gb"], 16)
            self.assertIn("этой конфигурации", response.text)

    def test_incomplete_card_never_calls_model(self):
        with patch("noutmetr.web.routes.catalog.catalog", return_value=[row(gpu="Не указана")]), patch(
            "noutmetr.web.price_advice.prediction"
        ) as forecast:
            response = self.client.get("/offers/demo")
            self.assertEqual(response.status_code, 200)
            self.assertIn("не хватает характеристик", response.text)
            forecast.assert_not_called()
