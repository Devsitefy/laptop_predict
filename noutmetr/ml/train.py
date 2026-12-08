import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.metrics import mean_absolute_error, median_absolute_error, r2_score
from sklearn.model_selection import GroupKFold, GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder

from noutmetr.config import DATA_DIR
from noutmetr.ml.features import CAT, NUM, FEATURES, EXTRA_CAT, EXTRA_NUM, enrich


def tree_pipe(estimator, expanded):
    cat = CAT + EXTRA_CAT if expanded else CAT
    num = NUM + EXTRA_NUM if expanded else NUM
    return Pipeline([("features", ColumnTransformer([("category", OneHotEncoder(handle_unknown="ignore"), cat),
                                                    ("numeric", "passthrough", num)])),
                     ("model", estimator)])


def candidates(include_catboost=True):
    forest = tree_pipe(RandomForestRegressor(n_estimators=300, min_samples_leaf=2, random_state=42, n_jobs=2), False)
    extra = tree_pipe(ExtraTreesRegressor(n_estimators=330, min_samples_leaf=2, max_features=.9, random_state=42, n_jobs=2), True)
    enc = ColumnTransformer([("category", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1),
                              ["brand", "cpu_line", "cpu_suffix", "gpu_line"]),
                             ("numeric", "passthrough", NUM + EXTRA_NUM)])
    hist = Pipeline([("features", enc), ("model", HistGradientBoostingRegressor(
        loss="absolute_error", max_iter=230, min_samples_leaf=11, learning_rate=.075,
        l2_regularization=.7, categorical_features=[0, 1, 2, 3], random_state=42))])
    log_target = lambda reg: TransformedTargetRegressor(regressor=reg, func=np.log, inverse_func=np.exp)
    models = {
        "median": (DummyRegressor(strategy="median"), False),
        "random_forest": (forest, False),
        "extra_trees_log": (log_target(extra), True),
        "hist_boost": (hist, True),
    }
    if not include_catboost:
        return models
    try:
        from catboost import CatBoostRegressor
    except ImportError:
        pass
    else:
        def cb(loss):
            return CatBoostRegressor(iterations=700, depth=6, learning_rate=.055, l2_leaf_reg=4,
                                     cat_features=CAT + EXTRA_CAT, verbose=False, random_seed=42,
                                     thread_count=3, allow_writing_files=False, loss_function=loss)
        models["catboost_log"] = (cb("RMSE"), True)
        models["catboost_mae"] = (cb("MAE"), True)
    return models


def scores(y, preds):
    affordable = y <= 100000
    return {"mae_rub": round(mean_absolute_error(y, preds), 2),
            "mean_bias_rub": round(float(np.mean(preds - y)), 2),
            "median_absolute_error_rub": round(median_absolute_error(y, preds), 2),
            "mae_under_100k_rub": round(mean_absolute_error(y[affordable], preds[affordable]), 2) if affordable.any() else None,
            "under_100k_rows": int(affordable.sum()), "r2": round(r2_score(y, preds), 4)}


def train(csv_path, output, include_catboost=True):
    data = pd.read_csv(csv_path).drop_duplicates(["store", "sku"], keep="last")
    data = data.dropna(subset=FEATURES + ["price_rub", "family"])
    if len(data) < 100 or data["family"].nunique() < 12:
        raise ValueError("Для обучения нужно хотя бы 100 предложений и 12 групп моделей.")
    x, y = data[FEATURES].reset_index(drop=True), data["price_rub"].reset_index(drop=True).to_numpy()
    full = enrich(x)
    groups = data["family"].reset_index(drop=True)
    dev, test = next(GroupShuffleSplit(n_splits=1, test_size=.2, random_state=42).split(x, y, groups))
    assert set(groups.iloc[dev]).isdisjoint(groups.iloc[test])
    folds = list(GroupKFold(n_splits=4).split(x.iloc[dev], y[dev], groups.iloc[dev]))
    results, bench, estimators = {}, {}, candidates(include_catboost)
    for name, (model, expanded) in estimators.items():
        use_log = name == "catboost_log"
        frame = full if expanded else x
        pred = np.zeros(len(dev))
        for tr, va in folds:
            model.fit(frame.iloc[dev[tr]], np.log(y[dev[tr]]) if use_log else y[dev[tr]])
            val = model.predict(frame.iloc[dev[va]])
            pred[va] = np.exp(val) if use_log else val
        results[name] = scores(y[dev], pred)
        print(name, results[name], flush=True)
    winner = min((n for n in results if n != "median"), key=lambda n: results[n]["mae_rub"])
    for name in dict.fromkeys(["median", "random_forest", winner]):
        model, expanded = estimators[name]
        frame = full if expanded else x
        use_log = name == "catboost_log"
        model.fit(frame.iloc[dev], np.log(y[dev]) if use_log else y[dev])
        val = model.predict(frame.iloc[test])
        bench[name] = scores(y[test], np.exp(val) if use_log else val)
    model, expanded = estimators[winner]
    use_log = winner == "catboost_log"
    model.fit(full if expanded else x, np.log(y) if use_log else y)
    report = {
        "rows": len(x), "train_rows": len(dev), "test_rows": len(test),
        "groups": int(groups.nunique()), "winner": winner, "selection_cv": results, "holdout": bench,
        **bench[winner], "median_mae_rub": bench["median"]["mae_rub"],
    }
    output.mkdir(parents=True, exist_ok=True)
    temp = output / "model.tmp"
    joblib.dump({"pipeline": model, "enriched": expanded, "use_log": use_log,
                 "options": {k: sorted(x[k].unique().tolist()) for k in FEATURES}}, temp, compress=3)
    temp.replace(output / "model.joblib")
    (output / "metrics.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--csv", type=Path, default=DATA_DIR / "laptops_ru.csv")
    p.add_argument("--output", type=Path, default=DATA_DIR)
    args = p.parse_args()
    print(json.dumps(train(args.csv, args.output), indent=2))
