import re
import unittest

from fastapi.testclient import TestClient

from noutmetr.catalog.components import brand_label, cpu_label, gpu_label
from noutmetr.web.app import app
from noutmetr.catalog.repository import catalog


class ComponentsTest(unittest.TestCase):
    def test_graphics_aliases(self):
        for x in ("Nvidia 3050", "GeForce 3050", "RTX3050", "GeForce RTX 3050 6 ГБ"):
            self.assertEqual(gpu_label(x), "NVIDIA GeForce RTX 3050")
        for a,b in (("GeForce RTX 3050 Ti", "RTX 3050"), ("RTX 4070 SUPER","RTX 4070"),
                    ("RTX 4060", "RTX A4000"), ("AMD Radeon RX 5500","NVIDIA 5500"),
                    ("Intel Arc 140V", "Intel Arc 140T"), ("Intel Graphics", "Intel UHD Graphics")):
            self.assertNotEqual(gpu_label(a),gpu_label(b))
        self.assertEqual(gpu_label("AMD Radeon Graphics 780M"),gpu_label("Radeon 780M"))
        self.assertEqual(gpu_label("Arc Graphics"),gpu_label("Intel Arc Graphics"))

    def test_cpu_aliases(self):
        self.assertEqual(cpu_label("Intel i7-13620H 2.4 ГГц"), cpu_label("Core i7 13620H"))
        self.assertEqual(cpu_label("Ryzen 7-7735HS"), cpu_label("AMD Ryzen 7 7735HS"))
        self.assertEqual(cpu_label("Apple M M5"), cpu_label("M5"))
        self.assertNotEqual(cpu_label("Apple M5 Pro"), cpu_label("Apple M5"))
        self.assertNotEqual(cpu_label("Intel Core Ultra 7 155H"), cpu_label("Intel Core 7 155H"))
        self.assertNotEqual(cpu_label("AMD Ryzen 5 PRO 7535U"),cpu_label("Ryzen 5 7535U"))

    def test_brand(self):
        self.assertEqual(brand_label("HP Inc."), brand_label("HP"))
        self.assertNotEqual(brand_label("HPE"), brand_label("HP"))

    def test_live_snapshot_dropdown_and_api(self):
        row = next(r for r in catalog() if gpu_label(r["gpu"]) == "NVIDIA GeForce RTX 3050")
        c = TestClient(app)
        fields = ["brand","cpu","gpu","ram_gb","ssd_gb","screen_in"]
        payload = {k: row[k] for k in fields}
        outputs = []
        for alias in ("NVIDIA 3050", "GeForce 3050", "RTX3050"):
            r = c.post("/api/match",json={**payload,"gpu":alias})
            self.assertEqual(r.status_code,200)
            result = r.json()
            self.assertGreater(result["exact_count"],0)
            outputs.append((result["exact_count"],result["prediction_rub"],result["lowest"]))
        self.assertEqual(len(set(outputs)),1)
        self.assertIsNotNone(outputs[0][1])
        html = c.get("/", params={"gpu": "NVIDIA GeForce RTX 3050"}).text
        gpu = re.search(r'<datalist id="upgrade-gpus">.*?</datalist>', html, re.S)[0]
        self.assertEqual(len(re.findall(r'<option value="NVIDIA GeForce RTX 3050"', gpu)), 1)
        self.assertRegex(html, r'name="gpu"[^>]+value="NVIDIA GeForce RTX 3050"')
