"""Price service. The Streamlit and CLI front ends share the same prediction path."""
import math
import numpy as np
import pandas as pd
from features import CATEGORICAL, FIELDS, build_features, normal, valid_text

class LaptopPredictor:
    def __init__(self, pipeline):
        self.pipeline = pipeline
        if tuple(pipeline.feature_names_in_) != FIELDS:
            raise ValueError("Список входных признаков модели не совпадает с приложением.")
        pre = pipeline.named_steps["preprocess"]
        _, cats, columns = next(item for item in pre.transformers_ if item[0] == "cat")
        self.options = {
            c: tuple(v for v in values if valid_text(c, v))
            for c, values in zip(columns, cats.named_steps["ohe"].categories_)
        }
        self.matching = {
            c: {**{normal(v): v for v in values}, **{v: v for v in values}}
            for c, values in self.options.items()
        }
        numerical = next(item for item in pre.transformers_ if item[0] == "num")
        median = numerical[1].named_steps["imputer"].statistics_
        self.rating_median = float(median[list(numerical[2]).index("Rating")])

    def predict(self, raw):
        row, matches = {}, []
        for key in CATEGORICAL:
            value = raw.get(key)
            if value is None or value == "":
                continue
            if not isinstance(value, str):
                raise ValueError(f"{key}: ожидается текст.")
            canonical = self.matching[key].get(value, self.matching[key].get(normal(value)))
            if canonical is None:
                raise ValueError(f"{key}: такого значения нет в списке модели. Выберите известное значение или оставьте поле пустым.")
            row[key] = canonical
            matches.append(key)
        if not all(k in row for k in ("Generation", "Ram", "SSD")):
            raise ValueError("Выберите процессор, ОЗУ и накопитель.")
        row["Rating"] = raw.get("Rating")
        features = build_features(row, bounds=(1, 100))
        frame = pd.DataFrame([features], columns=FIELDS)
        price = float(self.pipeline.predict(frame)[0])
        if not math.isfinite(price) or price <= 0:
            raise ValueError("Модель не дала корректную положительную оценку.")
        return price, frame, matches

def format_price(price):
    return f"{price:,.0f}".replace(",", " ")
