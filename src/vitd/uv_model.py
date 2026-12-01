"""Hourly UV index model from ERA5 meteorological variables.

Why: CAMS UV is only available from October 2022, but ERA5 has radiation and
cloud cover from 1990. Learning UV = f(sun, radiation, clouds, season) over the
overlap period lets us reconstruct 35 years of UV and study the climatology of
vitamin D synthesis.

Usage:
    python -m vitd.uv_model            # train, evaluate and print metrics
    python -m vitd.uv_model --backcast # also reconstruct 1990-present and save it
"""
from __future__ import annotations

import argparse

import joblib
import numpy as np
import pandas as pd
from scipy.optimize import curve_fit
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, precision_score, r2_score, recall_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from vitd.config import DATA_PROCESSED
from vitd.db import connect

SOLAR_CONSTANT = 1361.0
TEST_MONTHS = 12
FEATURES = [
    "solar_elev_deg", "sin_elev", "ghi_wm2", "diffuse_frac", "clearness",
    "cloud_pct", "cloud_low_pct", "sunshine_h", "doy_sin", "doy_cos", "lat",
]
MODEL_PATH = DATA_PROCESSED / "uv_model.joblib"
BACKCAST_PATH = DATA_PROCESSED / "uv_backcast.parquet"


# ---------------------------------------------------------------- data

def load_hourly(only_with_uv: bool) -> pd.DataFrame:
    where = "AND f.uvi IS NOT NULL" if only_with_uv else ""
    with connect(read_only=True) as con:
        return con.execute(f"""
            SELECT f.city_id, f.time_utc, f.local_date, c.lat,
                   f.solar_elev_deg, f.ghi_wm2, f.diffuse_wm2, f.cloud_pct,
                   f.cloud_low_pct, f.sunshine_h, f.uvi, f.uvi_clear
            FROM marts.fct_hourly f
            JOIN staging.cities c USING (city_id)
            WHERE f.solar_elev_deg > 0 {where}
            ORDER BY f.time_utc
        """).df()


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    sin_e = np.sin(np.radians(df["solar_elev_deg"]))
    df["sin_elev"] = sin_e
    # clearness index: fraction of extraterrestrial radiation reaching the ground
    df["clearness"] = (df["ghi_wm2"] / (SOLAR_CONSTANT * sin_e)).clip(0, 1.2)
    df["diffuse_frac"] = (df["diffuse_wm2"] / df["ghi_wm2"].where(df["ghi_wm2"] > 0)).fillna(1).clip(0, 1)
    doy = pd.to_datetime(df["time_utc"]).dt.day_of_year
    df["doy_sin"] = np.sin(2 * np.pi * doy / 365.25)
    df["doy_cos"] = np.cos(2 * np.pi * doy / 365.25)
    return df


def temporal_split(df: pd.DataFrame):
    cutoff = pd.to_datetime(df["time_utc"]).max() - pd.DateOffset(months=TEST_MONTHS)
    is_test = pd.to_datetime(df["time_utc"]) > cutoff
    return df[~is_test], df[is_test], cutoff


# ---------------------------------------------------------------- models

def clear_sky_curve(sin_elev, a, b):
    """Physical baseline: clear-sky UVI ~ a * sin(h)^b (no clouds)."""
    return a * np.power(np.clip(sin_elev, 1e-6, None), b)


class ClearSkyBaseline:
    """Ignores clouds: what an app that only looks at the sun position would say."""

    def fit(self, X, y):
        (self.a, self.b), _ = curve_fit(clear_sky_curve, X["sin_elev"], y, p0=(10, 1.5))
        return self

    def predict(self, X):
        return clear_sky_curve(X["sin_elev"].to_numpy(), self.a, self.b)


def build_models():
    return {
        "Physical (clear sky)": ClearSkyBaseline(),
        "Linear regression": make_pipeline(StandardScaler(), LinearRegression()),
        "Gradient boosting": HistGradientBoostingRegressor(
            max_iter=400, learning_rate=0.05, max_leaf_nodes=31,
            l2_regularization=1.0, random_state=42,
        ),
    }


def metrics(y_true, y_pred) -> dict:
    y_pred = np.clip(y_pred, 0, None)
    hit_true, hit_pred = y_true >= 3, y_pred >= 3
    return {
        "MAE": mean_absolute_error(y_true, y_pred),
        "RMSE": mean_squared_error(y_true, y_pred) ** 0.5,
        "R2": r2_score(y_true, y_pred),
        "precision UVI>=3": precision_score(hit_true, hit_pred, zero_division=0),
        "recall UVI>=3": recall_score(hit_true, hit_pred, zero_division=0),
    }


def train_and_evaluate():
    df = add_features(load_hourly(only_with_uv=True))
    train, test, cutoff = temporal_split(df)
    fitted, rows = {}, []
    for name, model in build_models().items():
        # the baseline is fitted to uvi_clear (it is a clear-sky model)
        target = train["uvi_clear"] if isinstance(model, ClearSkyBaseline) else train["uvi"]
        model.fit(train[FEATURES], target)
        fitted[name] = model
        rows.append({"model": name, **metrics(test["uvi"].to_numpy(), model.predict(test[FEATURES]))})
    results = pd.DataFrame(rows).set_index("model")
    return fitted, results, train, test, cutoff


def backcast(model) -> pd.DataFrame:
    """Apply the model to every daylight hour of ERA5 (1990 -> present)."""
    df = add_features(load_hourly(only_with_uv=False))
    df["uvi_hat"] = np.clip(model.predict(df[FEATURES]), 0, None)
    return df[["city_id", "time_utc", "uvi_hat"]]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--backcast", action="store_true")
    a = p.parse_args()

    fitted, results, train, test, cutoff = train_and_evaluate()
    print(f"Train: {len(train):,} hours | Test: {len(test):,} hours (from {cutoff:%Y-%m-%d})")
    print(results.round(3).to_string())

    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": fitted["Gradient boosting"], "features": FEATURES}, MODEL_PATH)

    if a.backcast:
        # Refit on all data before reconstructing the past.
        full = pd.concat([train, test])
        final = build_models()["Gradient boosting"].fit(full[FEATURES], full["uvi"])
        joblib.dump({"model": final, "features": FEATURES}, MODEL_PATH)
        bc = backcast(final)
        bc.to_parquet(BACKCAST_PATH, index=False)
        print(f"Backcast: {len(bc):,} hours -> {BACKCAST_PATH}")


if __name__ == "__main__":
    main()
