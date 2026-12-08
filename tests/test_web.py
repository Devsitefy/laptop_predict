import unittest

from fastapi.testclient import TestClient

from noutmetr.catalog.matching import search_offers
from noutmetr.ml.features import FEATURES
from noutmetr.web.app import app
from noutmetr.catalog.repository import catalog


class SmokeTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.row = next(r for r in catalog() if r["gpu"] != "Не указана")

    def options(self):
        return {key: self.row[key] for key in FEATURES}

    def test_pages(self):
        for path in ("/", "/catalog", "/estimate", f"/offers/{self.row['sku']}", "/openapi.json", "/static/style.css"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)
        self.assertIn("Подберите ноутбук", self.client.get("/").text)

    def test_empty_search(self):
        r = self.client.get("/catalog", params={"q": "unlikely-no-such-item"})
        self.assertIn("Найдено: 0", r.text)

    def test_predict(self):
        payload = self.options()
        response = self.client.post("/api/predict", json=payload)
        self.assertEqual(response.status_code, 200)
        self.assertGreater(response.json()["price_rub"], 0)
        payload["ram_gb"] = 0
        self.assertEqual(self.client.post("/api/predict", json=payload).status_code, 422)

    def test_match(self):
        res = self.client.post("/api/match", json=self.options())
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn(self.row["sku"], [item["sku"] for item in data["exact"]])
        self.assertGreater(data["prediction_rub"], 0)
        view = self.client.post("/match", json=self.options())
        self.assertIn("Точные совпадения", view.text)
        self.assertIn(self.row["url"], view.text)
        result = self.client.post("/api/match", json={**self.options(), "budget": 5000})
        self.assertEqual(result.json()["within_budget"], 0)
        self.assertIsNotNone(result.json()["lowest"])

    def test_reference_excludes_weaker(self):
        cfg = {"brand": "", "cpu": "Intel Core i5 1335U", "gpu": "Intel Iris Xe Graphics",
               "ram_gb": 16, "ssd_gb": 512, "screen_in": 15.6, "budget": 90000}
        base = {**cfg, "store": "A", "price_rub": 65000}
        rows = [base, {**base, "price_rub": 74000}, {**base, "store": "B", "price_rub": 95000},
                {**base, "price_rub": 41000, "ram_gb": 8}, {**base, "price_rub": 79000, "ssd_gb": 1000}]
        result = search_offers(rows, cfg)
        self.assertEqual(result["reference"], 74000)
        self.assertEqual(result["within_budget"], 2)
        self.assertEqual(result["alternatives"][0]["changes"], ["SSD: 1000 вместо 512 ГБ"])
