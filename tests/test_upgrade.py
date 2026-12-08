import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient

from noutmetr.catalog.upgrade import PROFILES, RAM_TARIFFS, SSD_TARIFFS, compare, offers_for
from noutmetr.catalog.upgrade_search import cpu_matches, ranked_search
from noutmetr.tasks import app as celery_app
from noutmetr.web.app import app

NOW = datetime.now(timezone.utc)


def listing(part_no, ram, ssd, price, when=NOW):
    return {"name": f"Lenovo ({part_no})", "brand": "Lenovo", "ram_gb": ram, "sku": part_no,
            "ssd_gb": ssd, "price_rub": price, "store": "Test", "observed_at": when.isoformat(),
            "cpu": "Intel Core i7 13620H", "gpu": "Intel UHD Graphics"}



class UpgradeTests(unittest.TestCase):
    def setUp(self):
        self.t14 = PROFILES["t14"]
        self.rows = [
            listing("21MC000CUS", 16, 512, 120_000),
            listing("21MC000CUS", 16, 512, 125_000),
            listing("21MC004YUS", 32, 512, 150_000),
        ]

    def test_compare_and_fixed_labor(self):
        result = compare(self.rows, self.t14, 32, 512, now=NOW)
        self.assertEqual(result["total"], 140_500)
        self.assertEqual(result["difference"], 9_500)
        self.assertEqual(result["break_even"], 28_000)

    def test_tariffs_and_no_ram_requests(self):
        self.assertEqual(RAM_TARIFFS, {
            ("DDR4", 8): 8_000, ("DDR4", 16): 12_000, ("DDR5", 8): 10_000, ("DDR5", 16): 18_500,
        })
        self.assertEqual(SSD_TARIFFS, {512: 6_000, 1024: 12_000})
        self.assertEqual(set(celery_app.conf.beat_schedule), {"daily-prices-and-model"})
        for (generation, size), price in RAM_TARIFFS.items():
            profile = replace(self.t14, ram_type=generation, ram_module_gb=size)
            result = compare(self.rows, profile, 32, 512, now=NOW)
            self.assertEqual(result["parts"][0]["price"], price)

    def test_missing_and_stale(self):
        result = compare(self.rows, self.t14, 32, 1000, now=NOW)
        self.assertEqual(result["total"], 152_500)
        self.assertIsNone(result["ready"])
        self.assertEqual(len(result["parts"]), 2)
        self.assertIsNone(compare(self.rows, self.t14, 32, 512, now=NOW + timedelta(days=2))["base"])

    def test_exact_article_and_stock_configuration(self):
        self.assertFalse(offers_for([
            listing("21MC000CUSX", 16, 512, 50_000),
            listing("21MC000CUS-WIN", 16, 512, 50_000),
            listing("21MC000CUS", 32, 512, 50_000),
            listing("21MC000CUS", 16, 512, -1),
        ], self.t14.base))
        self.assertTrue(offers_for(self.rows, self.t14.base))

    def test_loq_parts_and_no_ready(self):
        result = compare([listing("83JC0057PS", 16, 512, 95_000)], PROFILES["loq"], 32, 1000,
                         now=NOW)
        self.assertEqual(result["ssd_after"], 1024)
        self.assertIsNone(result["ready"])
        self.assertEqual(result["total"], 140_000)
        self.assertEqual(result["parts"][1]["price"], 6_000)

    def test_family_and_exact_cpu_filters(self):
        for request in ("i7", "Intel Core i7", "интел ай17", "i7-13620H"):
            self.assertTrue(cpu_matches("Intel Core i7 13620H", request))
        self.assertFalse(cpu_matches("Intel Core Ultra 7 155H", "i7"))
        self.assertFalse(cpu_matches("Intel Core i7 1355U", "i7-13620H"))

    def test_ranked_search_caps_and_ties(self):
        rows = [
            listing("83HF00JGUS", 16, 512, 70_000),
            listing("UNKNOWN", 16, 512, 10_000),
            listing("READY", 32, 512, 95_000),
            listing("READY-TIE", 32, 512, 90_500),
            listing("OTHER-CPU", 32, 512, 20_000) | {"cpu": "Intel Core i5 13420H"},
            listing("STALE", 32, 512, 30_000, NOW - timedelta(hours=40)),
        ]
        data = ranked_search(rows, "i7", "", 32, 512, now=NOW)
        self.assertEqual([x["row"]["sku"] for x in data["results"]], ["READY-TIE", "83HF00JGUS", "READY"])
        self.assertEqual(data["ready_count"], 2)
        self.assertEqual(data["results"][1]["total"], 90_500)
        self.assertEqual(data["results"][1]["ram"], 32)
        self.assertEqual(ranked_search(rows, "i7", "RTX 3050", 32, 512, now=NOW)["results"], [])
        ssd = ranked_search(rows, "i7", "", 32, 1000, now=NOW)["results"][0]
        self.assertEqual(ssd["total"], 102_500)
        self.assertEqual(ssd["ssd"], 1024)

    def test_web(self):
        rows = [listing("83HF00JGUS", 16, 512, 70_000), listing("READY", 32, 512, 95_000)]
        with TestClient(app) as client:
            self.assertEqual(client.get("/upgrade").status_code, 200)
            self.assertEqual(client.get("/upgrade?ram=257").status_code, 422)
            with patch("noutmetr.web.routes.upgrade.catalog", return_value=rows):
                response = client.get("/upgrade?cpu=Intel+Core+i7&ram=32&ssd=512")
                self.assertEqual(response.status_code, 200)
                self.assertIn("4\xa0500", response.text)
                self.assertLess(response.text.index("С АПГРЕЙДОМ"), response.text.index("ГОТОВЫЙ"))
