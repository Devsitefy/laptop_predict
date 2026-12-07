"""Optional repeatable training with an independently supplied, documented CSV."""
import argparse
import json
import math
from pathlib import Path
import re

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from features import CATEGORICAL, FIELDS, NUMERICAL, build_features, normal

CURRENCIES = {"INR": ("₹", "INR", "Rs.", "Rs"), "RUB": ("₽", "RUB"),
              "USD": ("$", "USD"), "EUR": ("€", "EUR")}
NUMBER = re.compile(r"(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})(?:\.\d{1,2})?")

def parse_price(value, currency):
    """Accept plain positive numbers and explicit, unambiguous thousands separators."""
    if pd.isna(value):
        return math.nan
    token = str(value).strip()
    for code, markers in CURRENCIES.items():
        for mark in markers:
            if mark in token:
                if currency != code:
                    raise ValueError(f"Найдена цена с обозначением {mark!r}, но объявлено {currency}.")
                token = token.replace(mark, "").strip()
    token = re.sub(r"(?<=\d)\s+(?=\d{3}(?:\s|\.|$))", "", token)
    if not NUMBER.fullmatch(token):
        raise ValueError(f"Неоднозначный формат цены: {value!r}. Используйте число с точкой для дробной части.")
    amount = float(token.replace(",", ""))
    if not math.isfinite(amount) or amount <= 0:
        raise ValueError(f"Цена должна быть положительной: {value!r}.")
    return amount

def make_pipeline():
    cat = Pipeline([
        ("imputer", SimpleImputer(strategy="constant", fill_value="missing", keep_empty_features=True)),
        ("ohe", OneHotEncoder(handle_unknown="ignore")),
    ])
    num = Pipeline([("imputer", SimpleImputer(strategy="median", keep_empty_features=True))])
    pre = ColumnTransformer([("cat", cat, list(CATEGORICAL)), ("num", num, list(NUMERICAL))])
    return Pipeline([("preprocess", pre), ("model", RandomForestRegressor(
        n_estimators=300, random_state=42, min_samples_leaf=2, n_jobs=-1
    ))])

def evaluate(path, *, currency, price_column, test_size=.2):
    raw = pd.read_csv(path, encoding="utf-8-sig")
    raw.columns = raw.columns.str.strip()
    required = {"Model", "Generation", "Ram", "SSD", price_column}
    missing = required - set(raw.columns)
    if missing:
        raise ValueError("В CSV нет колонок: " + ", ".join(sorted(missing)))
    n_input = len(raw)
    raw = raw.drop_duplicates().dropna(subset=["Model", price_column])
    rows, prices, groups = [], [], []
    for rec in raw.to_dict("records"):
        label = normal(rec["Model"])
        if not label or label == "missing":
            continue
        rating = rec.get("Rating")
        if isinstance(rating, str):
            rec["Rating"] = float(rating.strip()) if rating.strip() else None
        feats = build_features(rec, bounds=(1, 100))
        if any(pd.isna(feats[k]) for k in ("Generation", "Ram", "SSD")):
            continue
        rows.append(feats)
        prices.append(parse_price(rec[price_column], currency))
        groups.append(label)
    if len(set(groups)) < 12:
        raise ValueError("Для разбиения требуется хотя бы 12 различных названий модели; это минимум скрипта, не гарантия качества.")
    X, y = pd.DataFrame(rows, columns=FIELDS), pd.Series(prices)
    tr, te = next(GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=42).split(X, y, groups))
    assert not {groups[i] for i in tr} & {groups[i] for i in te}
    model = make_pipeline().fit(X.iloc[tr], y.iloc[tr])
    prediction = model.predict(X.iloc[te])
    baseline = DummyRegressor(strategy="median").fit(X.iloc[tr], y.iloc[tr])
    base_prediction = baseline.predict(X.iloc[te])
    return model, {
        "currency": currency, "csv_rows": n_input, "eligible_rows": len(X),
        "train_rows": len(tr), "test_rows": len(te),
        "train_models": len({groups[i] for i in tr}), "test_models": len({groups[i] for i in te}),
        "split": "GroupShuffleSplit: exact normalized Model", "random_state": 42,
        "mae": float(mean_absolute_error(y.iloc[te], prediction)),
        "r2": float(r2_score(y.iloc[te], prediction)),
        "baseline_median_mae": float(mean_absolute_error(y.iloc[te], base_prediction)),
        "baseline_median_r2": float(r2_score(y.iloc[te], base_prediction)),
    }

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path)
    p.add_argument("--currency", required=True, choices=CURRENCIES)
    p.add_argument("--price-column", default="Price")
    p.add_argument("--output", type=Path, default=Path("generated"))
    args = p.parse_args()
    try:
        model, metrics = evaluate(args.csv, currency=args.currency, price_column=args.price_column)
        args.output.mkdir(parents=True, exist_ok=True)
        target = args.output / "trained_candidate.pkl"
        report = args.output / "metrics.json"
        if target.exists() or report.exists():
            raise ValueError("В папке уже есть результаты. Укажите новую папку --output.")
        joblib.dump(model, target, compress=3)
        report.write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError) as exc:
        p.exit(2, f"Ошибка: {exc}\n")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    print(f"Сохранено в {args.output}; комплектная модель не заменена.")

if __name__ == "__main__":
    main()
