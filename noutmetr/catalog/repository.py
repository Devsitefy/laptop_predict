import csv

from noutmetr.config import DATA_DIR


def catalog(path=None):
    path = DATA_DIR / "laptops_ru.csv" if path is None else path
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))
