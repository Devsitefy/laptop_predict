import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from noutmetr import tasks as jobs


class JobsTest(unittest.TestCase):
    def test_schedule(self):
        self.assertEqual(jobs.app.conf.timezone, "Europe/Moscow")
        entry = jobs.app.conf.beat_schedule["daily-prices-and-model"]
        self.assertEqual(entry["task"], "noutmetr.refresh_and_train")
        self.assertEqual(entry["schedule"].hour, {jobs.HOUR})
        self.assertEqual(entry["schedule"].minute, {jobs.MINUTE})

    def test_partial_refresh_keeps_model(self):
        with tempfile.TemporaryDirectory() as root, patch.object(jobs, "DATA", Path(root)), patch.object(jobs, "run") as run:
            model = Path(root) / "model.joblib"
            model.write_bytes(b"untouched")
            run.return_value = 30
            report = jobs.refresh(["oldi"])
            self.assertEqual(report["model"], "kept")
            self.assertEqual(model.read_bytes(), b"untouched")
            self.assertTrue((Path(root) / "refresh_status.json").exists())

    def test_gate(self):
        metrics = {"test_rows": 160, "under_100k_rows": 60, "mae_rub": 15000, "mae_under_100k_rub": 9500,
                   "holdout": {"median": {"mae_rub": 35000},
                               "random_forest": {"mae_rub": 23000, "mae_under_100k_rub": 11000}}}
        self.assertIsNone(jobs.promotion_reason(metrics))
        metrics["mae_rub"] = 31000
        self.assertIsNotNone(jobs.promotion_reason(metrics))
