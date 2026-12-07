import tempfile
import unittest
from pathlib import Path
import warnings

import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

from currency import RUB_PER_100_INR, inr_to_rub
from examples import CUSTOM, MAC, MSI
from features import build_features, capacity, cpu_counts
from model_io import load_model
from predictor import LaptopPredictor
from train import evaluate, parse_price

ROOT = Path(__file__).resolve().parents[1]

class ProjectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.predictor = LaptopPredictor(load_model())

    def test_artifact_contains_300_trees_and_preprocessor(self):
        self.assertEqual(self.predictor.pipeline.named_steps["model"].n_estimators, 300)
        self.assertEqual(self.predictor.rating_median, 62.)

    def test_size_conversion_and_core_name(self):
        self.assertEqual(capacity("1,5 ТБ SSD"), 1536.)
        self.assertEqual(cpu_counts("Quad Core, 8 Threads"), (4, 8))
        self.assertEqual(cpu_counts("10 Cores (2P + 8E), 12 Threads"), (10, 12))
        self.assertTrue(np.isnan(cpu_counts("12 Threads")[0]))

    def test_wrong_category_does_not_become_a_numeric_feature(self):
        row = build_features({"SSD":"15.6 inches, 1920 x 1080 pixels",
                              "Graphics":"1 Year Warranty", "Core":"16 GB DDR5 RAM"})
        for k in ("ssd_gb", "gpu_gb", "cores"):
            self.assertTrue(np.isnan(row[k]))

    def test_both_demos_predict_and_match_model_schema(self):
        p1, row1, matches1 = self.predictor.predict(MSI)
        p2, row2, matches2 = self.predictor.predict(MAC)
        self.assertEqual(len(matches1), 9)
        self.assertEqual(len(matches2), 9)
        self.assertTrue(0 < p1 != p2)
        self.assertGreater(p2, 0)
        self.assertAlmostEqual(p1, self.predictor.pipeline.predict(row1)[0])
        self.assertEqual(row2.iloc[0]["ram_gb"], 8)
        self.assertEqual(row2.iloc[0]["ssd_gb"], 256)
        self.assertEqual(row2.iloc[0]["cores"], 8)

    def test_missing_required_unknown_category_and_invalid_rating(self):
        for raw in ({}, {**MSI, "Generation":"no such processor"}, {**MSI, "Rating":101}):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                self.predictor.predict(raw)

    def test_missing_optional_fields_reaches_imputer(self):
        raw = {k: MSI[k] for k in ("Generation", "Ram", "SSD")}
        price, row, _ = self.predictor.predict(raw)
        self.assertGreater(price, 0)
        self.assertTrue(pd.isna(row.iloc[0]["Rating"]))

    def test_mismatched_artifact_is_refused(self):
        with tempfile.TemporaryDirectory() as td:
            x = Path(td) / "fake.pkl"
            x.write_bytes(b"not the model")
            with self.assertRaises(ValueError):
                load_model(x)

    def test_streamlit_ui_demo_and_invalid_input(self):
        a = AppTest.from_file(str(ROOT / "app.py")).run()
        a.button[0].click().run()
        self.assertFalse(list(a.exception))
        self.assertEqual(len(a.metric), 1)
        self.assertEqual(a.metric[0].value, "≈ 55 569 ₽")
        self.assertNotIn("₹", a.metric[0].value)
        a.selectbox[0].select(CUSTOM).run()
        a.button[0].click().run()
        self.assertFalse(list(a.exception))
        self.assertEqual(len(a.warning), 1)
        self.assertFalse(list(a.metric))
        self.assertIn("процессор", a.warning[0].value)

    def test_conversion_uses_100_inr_nominal(self):
        self.assertEqual(inr_to_rub(RUB_PER_100_INR, 100), RUB_PER_100_INR)
        self.assertEqual(inr_to_rub(RUB_PER_100_INR, 1000), 10 * RUB_PER_100_INR)

    def test_currency_parsing_distinguishes_foreign_and_invalid_prices(self):
        self.assertEqual(parse_price("₹1,02,990", "INR"), 102990)
        self.assertEqual(parse_price("12 400.50", "RUB"), 12400.5)
        for item in ("590,00", "$5", "0", "₹5"):
            with self.subTest(item=item), self.assertRaises(ValueError):
                parse_price(item, "RUB")

    def test_training_procedure_runs_with_disjoint_model_groups(self):
        records = [{**MSI, "Model": f"Example {i}", "Price": 30000 + 300 * i + r,
                    "Rating": 60 + i % 8} for i in range(20) for r in range(2)]
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "fixture.csv"
            pd.DataFrame(records).to_csv(path, index=False)
            _, metrics = evaluate(path, currency="INR", price_column="Price")
            self.assertEqual(metrics["train_models"] + metrics["test_models"], 20)
            self.assertEqual(metrics["test_rows"], 8)
            self.assertTrue(np.isfinite(metrics["mae"]))

if __name__ == "__main__":
    unittest.main()
