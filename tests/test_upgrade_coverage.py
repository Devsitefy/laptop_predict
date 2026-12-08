import unittest
from datetime import datetime, timezone

from noutmetr.catalog.upgrade_coverage import compatibility, coverage_stats, plan_for
from noutmetr.catalog.upgrade_search import ranked_search


def offer(name, brand="Lenovo", ram=16, ssd=512, price=55000, cpu="Intel Core i7 13620H"):
    return {"name": name, "brand": brand, "ram_gb": ram, "ssd_gb": ssd, "price_rub": price,
            "cpu": cpu, "gpu": "Intel UHD Graphics", "observed_at": datetime.now(timezone.utc).isoformat()}


class CoverageTests(unittest.TestCase):
    def test_exact_article_vs_platform_ram_layout(self):
        stock = {"ram": 16, "ssd": 512}
        exact = plan_for(offer("ThinkBook 14 G8 21SJ002AGQ"), stock, 32, 512)
        generic = plan_for(offer("ThinkBook 14 G8 21SJ00010Q"), stock, 32, 512)
        self.assertEqual(exact["parts"][0]["price"], 18500)
        self.assertEqual(exact["basis"], "Точный артикул")
        self.assertEqual(generic["parts"][0]["price"], 37000)
        self.assertIn("не подтверждена", generic["parts"][0]["recipe"])

    def test_amd_intel_and_ddr4_are_not_guessed(self):
        self.assertEqual(compatibility(offer("ThinkBook 14 G8 без артикула"))["ram_code"], "unknown")
        self.assertEqual(compatibility(offer("ThinkBook 21SJ002AGQ", "ASUS"))["ram_code"], "unknown")
        self.assertEqual(compatibility(offer("ASUS TUF FA608UHX", "ASUS"))["ram_code"], "unknown")
        msi = plan_for(offer("MSI Modern 15 F1MG-1290XRUY", "MSI"),
                       {"ram": 16, "ssd": 512}, 32, 512)
        self.assertEqual(msi["parts"][0]["price"], 24000)
        self.assertIn("DDR4", msi["parts"][0]["recipe"])
        stock = {"ram": 16, "ssd": 512}
        self.assertIsNone(plan_for(offer("Acer Nitro ANV15-52-UNKNOWN", "Acer"), stock, 32, 512))
        intel = plan_for(offer("Acer Nitro ANV15-52-70LN", "Acer"), stock, 32, 512)
        self.assertIn("DDR5", intel["parts"][0]["recipe"])
        self.assertIsNone(plan_for(offer("ThinkPad E16 Gen3 21TF004RFW", cpu="Intel Core Ultra 7 258V"),
                                   stock, 32, 512))

    def test_soldered_and_single_removable_slot(self):
        stock = {"ram": 16, "ssd": 512}
        mac = offer("MacBook Air 13", "Apple", cpu="Apple M4")
        slim = offer("IdeaPad Slim 3 16IRH10 83K20091PB")
        self.assertEqual(compatibility(mac)["ram_code"], "no")
        self.assertIsNone(plan_for(mac, stock, 32, 512))
        self.assertIsNone(plan_for(slim, stock, 32, 512))
        self.assertEqual(plan_for(slim, stock, 24, 512)["ram"], 24)

    def test_combined_plan_one_installation_and_count(self):
        item = offer("ThinkBook 14 21SJ002AGQ")
        ready = offer("Not in registry", ram=32, ssd=1024, price=90000)
        result = ranked_search([item, ready], "i7", "", 32, 1000)
        self.assertEqual(result["ready_count"], 1)
        self.assertEqual(result["upgrade_count"], 1)
        self.assertEqual(result["results"][0]["total"], 87500)
        self.assertEqual(result["results"][0]["install"], 2000)
        self.assertEqual(coverage_stats([item, ready])["to32"], 1)
        self.assertEqual(coverage_stats([item, ready])["unknown"], 1)
