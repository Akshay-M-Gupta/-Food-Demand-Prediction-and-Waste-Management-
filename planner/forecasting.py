"""Chronological demand forecasting pipeline trained on 2,030 real-world records."""
from functools import lru_cache
from math import sqrt
import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from .dataset import load_real_records

NUMERIC_COLS = ["week", "op_area", "base_price", "checkout_price", "discount_pct", "emailer_for_promotion", "homepage_featured"]
CAT_COLS = ["category", "cuisine", "center_type"]


def _to_arrays(records: list[dict]):
    X = [
        [
            r["week"],
            r["op_area"],
            r["base_price"],
            r["checkout_price"],
            r["discount_pct"],
            r["emailer_for_promotion"],
            r["homepage_featured"],
            r["category"],
            r["cuisine"],
            r["center_type"],
        ]
        for r in records
    ]
    y = np.array([r.get("num_orders", 0) for r in records], dtype=float)
    return np.array(X, dtype=object), y


def _preprocessor():
    return ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), list(range(len(NUMERIC_COLS)))),
            ("cat", OneHotEncoder(handle_unknown="ignore"), list(range(len(NUMERIC_COLS), len(NUMERIC_COLS) + len(CAT_COLS)))),
        ]
    )


def _candidates():
    return {
        "Historical mean baseline": DummyRegressor(strategy="mean"),
        "Linear regression": Pipeline([("prep", _preprocessor()), ("reg", LinearRegression())]),
        "Random forest": Pipeline(
            [
                ("prep", _preprocessor()),
                ("reg", RandomForestRegressor(n_estimators=100, max_depth=10, min_samples_leaf=4, random_state=42, n_jobs=1)),
            ]
        ),
        "Gradient boosting": Pipeline(
            [
                ("prep", _preprocessor()),
                ("reg", GradientBoostingRegressor(n_estimators=100, max_depth=4, random_state=42)),
            ]
        ),
    }


def _non_neg_preds(model, X) -> np.ndarray:
    return np.maximum(0, np.rint(model.predict(X))).astype(int)


def _calc_metrics(y_true, y_pred) -> dict:
    return {
        "mae": round(float(mean_absolute_error(y_true, y_pred)), 2),
        "rmse": round(sqrt(mean_squared_error(y_true, y_pred)), 2),
        "r2": round(float(r2_score(y_true, y_pred)), 3) if np.ptp(y_true) else None,
    }


@lru_cache(maxsize=1)
def study():
    records = sorted(load_real_records(), key=lambda r: (r["week"], r["center_id"], r["meal_id"]))
    # Chronological split by week: Weeks 1-87 train (60%), 88-116 val (20%), 117-145 test (20%)
    train_rows = [r for r in records if r["week"] <= 87]
    val_rows = [r for r in records if 88 <= r["week"] <= 116]
    test_rows = [r for r in records if r["week"] >= 117]

    X_train, y_train = _to_arrays(train_rows)
    X_val, y_val = _to_arrays(val_rows)
    X_test, y_test = _to_arrays(test_rows)
    X_trval, y_trval = _to_arrays(train_rows + val_rows)
    X_all, y_all = _to_arrays(records)

    candidates = _candidates()
    scores = []
    for name, model in candidates.items():
        model.fit(X_train, y_train)
        val_pred = _non_neg_preds(model, X_val)
        val_m = _calc_metrics(y_val, val_pred)
        # Re-fit on train+val before measuring untouched test weeks
        model_full = _candidates()[name].fit(X_trval, y_trval)
        test_pred = _non_neg_preds(model_full, X_test)
        test_m = _calc_metrics(y_test, test_pred)
        scores.append(
            {
                "name": name,
                "validation_mae": val_m["mae"],
                **test_m,
            }
        )

    winner = min(scores, key=lambda s: s["validation_mae"])["name"]
    winner_mae = next(s["mae"] for s in scores if s["name"] == winner)
    prod_model = _candidates()[winner].fit(X_all, y_all)
    lr_explainer = _candidates()["Linear regression"].fit(X_all, y_all)

    meta = {
        "total": len(records),
        "train": len(train_rows),
        "validation": len(val_rows),
        "test": len(test_rows),
        "train_weeks": "1–87",
        "val_weeks": "88–116",
        "test_weeks": "117–145",
        "winner": winner,
        "winner_test_mae": winner_mae,
        "results": scores,
        "categories": sorted({r["category"] for r in records}),
        "cuisines": sorted({r["cuisine"] for r in records}),
        "center_types": sorted({r["center_type"] for r in records}),
    }
    return prod_model, lr_explainer, meta


def forecast_demand(scenario: dict) -> dict:
    prod_model, lr_explainer, meta = study()
    base_price = float(scenario["base_price"])
    checkout_price = float(scenario["checkout_price"])
    discount_pct = round((base_price - checkout_price) / max(1.0, base_price) * 100.0, 2)
    row = {
        "week": int(scenario.get("week", 146)),
        "op_area": float(scenario.get("op_area", 4.0)),
        "base_price": base_price,
        "checkout_price": checkout_price,
        "discount_pct": discount_pct,
        "emailer_for_promotion": int(bool(scenario.get("emailer_for_promotion", 0))),
        "homepage_featured": int(bool(scenario.get("homepage_featured", 0))),
        "category": str(scenario.get("category", "Rice Bowl")),
        "cuisine": str(scenario.get("cuisine", "Indian")),
        "center_type": str(scenario.get("center_type", "TYPE_A")),
    }
    X_row, _ = _to_arrays([row])
    pred_qty = int(_non_neg_preds(prod_model, X_row)[0])
    uncertainty = round(meta["winner_test_mae"])

    # Explainable drivers from Linear regression coefficients on the scenario features
    prep = lr_explainer.named_steps["prep"]
    reg = lr_explainer.named_steps["reg"]
    transformed = prep.transform(X_row)
    arr = transformed.toarray()[0] if hasattr(transformed, "toarray") else transformed[0]
    feat_names = list(NUMERIC_COLS) + list(prep.named_transformers_["cat"].get_feature_names_out(CAT_COLS))
    contribs = []
    for name, val, coef in zip(feat_names, arr, reg.coef_):
        impact = float(val * coef)
        if abs(impact) > 0.5:
            contribs.append({"feature": name, "impact": round(impact, 1)})
    contribs.sort(key=lambda d: abs(d["impact"]), reverse=True)

    # 7-day operational horizon breakdown (scaling weekly order estimate cleanly per day with buffer info)
    daily_base = max(0, round(pred_qty / 7))
    seven_day = [
        {"day": f"Day {i}", "estimated_meals": max(0, round(daily_base * factor))}
        for i, factor in enumerate((0.95, 1.0, 1.0, 1.05, 1.1, 0.95, 0.95), start=1)
    ]

    return {
        "predicted_orders": pred_qty,
        "recommended_daily_prep": daily_base,
        "uncertainty_mae": uncertainty,
        "interval_low": max(0, pred_qty - uncertainty),
        "interval_high": pred_qty + uncertainty,
        "model": meta["winner"],
        "discount_pct": discount_pct,
        "top_drivers": contribs[:5],
        "seven_day_projection": seven_day,
    }
