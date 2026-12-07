"""Offline demo or prediction from a JSON file; no Streamlit server required."""
import argparse
import json
from pathlib import Path

from currency import AS_OF, RUB_PER_100_INR, inr_to_rub
from examples import MSI
from model_io import load_model
from predictor import LaptopPredictor, format_price

def main():
    parser = argparse.ArgumentParser(description="Демонстрационный прогноз цены ноутбука")
    parser.add_argument("--input", type=Path, help="")
    args = parser.parse_args()
    try:
        raw = json.loads(args.input.read_text(encoding="utf-8")) if args.input else MSI
        if not isinstance(raw, dict):
            raise ValueError("JSON должен содержать объект с характеристиками.")
        predictor = LaptopPredictor(load_model())
        price, _, matches = predictor.predict(raw)
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Ошибка: {exc}\n")
    print(f"Оценка: ≈ {format_price(inr_to_rub(RUB_PER_100_INR, price))} ₽ (курс Банка России на {AS_OF}; не цена российского магазина)")
    print("Признаки:", ", ".join(matches))

if __name__ == "__main__":
    main()
