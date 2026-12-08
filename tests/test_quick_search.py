import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from noutmetr.web.app import app
from noutmetr.catalog.repository import catalog
from noutmetr.ml import inference
from noutmetr.catalog.matching import search_parts


class QuickSearchTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.rows = catalog()
        self.item = next(r for r in self.rows if "3050" in r["gpu"])

    def test_cpu_only_and_gpu_only_work_without_model(self):
        with patch.object(inference, "artifact", side_effect=AssertionError("search loaded the model")):
            cpu = self.client.get("/search", params={"cpu": self.item["cpu"]})
            gpu = self.client.get("/search", params={"gpu": "NVIDIA 3050"})
        for r in (cpu, gpu):
            self.assertEqual(r.status_code, 200)
            self.assertIn("В магазин", r.text)
            self.assertNotIn("ОЦЕНКА МОДЕЛИ", r.text)
        self.assertIn('option value="NVIDIA GeForce RTX 3050" selected', gpu.text)

    def test_and_filter_sort_and_budget(self):
        exact = search_parts(self.rows, self.item["cpu"], "GeForce 3050")
        self.assertIn(self.item["sku"], [r["sku"] for r in exact])
        self.assertEqual([int(r["price_rub"]) for r in exact], sorted(int(r["price_rub"]) for r in exact))
        page = self.client.get("/search", params={"gpu": "RTX3050", "budget": 5000})
        if not search_parts(self.rows, gpu="RTX3050", budget=5000):
            self.assertIn("Подходящих предложений нет", page.text)

    def test_empty_and_invalid_budget(self):
        self.assertIn("Выберите хотя бы", self.client.get("/search",params={"brand":"MSI"}).text)
        self.assertIn("Укажите бюджет", self.client.get("/search",params={"gpu":"RTX3050","budget":"bad"}).text)
