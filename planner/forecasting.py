"""Chronological model comparison and prospective forecasting."""
from datetime import date
from functools import lru_cache
from math import sqrt
import json
import numpy as np
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

MODEL_NAMES = ("Historical mean", "Linear regression", "Random forest")


def features(row):
    day = date.fromisoformat(row["date"])
    return [row["expected_visitors"], row["holiday"], row["event"], day.weekday(), day.month]


def models():
    return {
        MODEL_NAMES[0]: DummyRegressor(strategy="mean"),
        MODEL_NAMES[1]: LinearRegression(),
        MODEL_NAMES[2]: RandomForestRegressor(n_estimators=80, min_samples_leaf=4, random_state=42, n_jobs=1),
    }


def predictions(model, x):
    return np.maximum(0, np.rint(model.predict(x))).astype(int)


def metrics(y, p):
    return {
        "mae": round(float(mean_absolute_error(y, p)), 2),
        "rmse": round(sqrt(mean_squared_error(y, p)), 2),
        "r2": round(float(r2_score(y, p)), 3) if np.ptp(y) else None,
        "surplus": int(np.maximum(p - y, 0).sum()),
        "shortage": int(np.maximum(y - p, 0).sum()),
    }


@lru_cache(maxsize=8)
def evaluate(serialized):
    rows = json.loads(serialized)
    x = np.array([features(row) for row in rows])
    y = np.array([row["served"] + row["unserved"] for row in rows])
    n = len(rows)
    train, validation = int(n * .6), int(n * .8)
    candidates = models()
    validation_scores = {}
    for name, model in candidates.items():
        model.fit(x[:train], y[:train])
        validation_scores[name] = float(mean_absolute_error(y[train:validation], predictions(model, x[train:validation])))
    winner = min(validation_scores, key=validation_scores.get)
    results = []
    for name, model in candidates.items():
        model.fit(x[:validation], y[:validation])
        p = predictions(model, x[validation:])
        results.append({"name": name, "validation_mae": round(validation_scores[name], 2), **metrics(y[validation:], p)})
    actual_prepared = np.array([row["prepared"] for row in rows[validation:]])
    historical = metrics(y[validation:], actual_prepared)
    production_model = models()[winner].fit(x, y)
    return {
        "results": results, "winner": winner, "train": train, "validation": validation-train,
        "test": n-validation, "test_start": rows[validation]["date"], "historical": historical,
    }, production_model


def analyze(rows):
    return evaluate(json.dumps(rows, sort_keys=True))[0]


def predict(rows, scenario):
    report, model = evaluate(json.dumps(rows, sort_keys=True))
    quantity = int(predictions(model, [features(scenario)])[0])
    return quantity, report["winner"]
