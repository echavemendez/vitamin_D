"""Hourly ERA5 reanalysis (Open-Meteo Archive API).

models=era5 is forced so the series is homogeneous since 1990 (the default mixes
models of different resolution depending on the year).

Usage:
    python -m vitd.ingest.open_meteo              # 1990 -> today, all cities
    python -m vitd.ingest.open_meteo --start 2022-01-01
"""
import argparse
import datetime as dt

from vitd.config import DATA_RAW, load_cities
from vitd.ingest._http import get_json, hourly_frame

URL = "https://archive-api.open-meteo.com/v1/archive"
VARIABLES = [
    "shortwave_radiation",
    "diffuse_radiation",
    "cloud_cover",
    "cloud_cover_low",
    "sunshine_duration",
    "temperature_2m",
]
OUT = DATA_RAW / "era5"
ERA5_LAG_DAYS = 6  # ERA5 is published with a ~5 day delay


def year_chunks(start: dt.date, end: dt.date, years: int = 4):
    s = start
    while s <= end:
        e = min(dt.date(s.year + years, 1, 1) - dt.timedelta(days=1), end)
        yield s, e
        s = e + dt.timedelta(days=1)


def fetch_city(city: dict, start: dt.date, end: dt.date) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for s, e in year_chunks(start, end):
        path = OUT / f"{city['id']}_{s}_{e}.parquet"
        if path.exists():
            continue
        print(f"ERA5 {city['id']} {s} -> {e}")
        payload = get_json(URL, {
            "latitude": city["lat"], "longitude": city["lon"],
            "start_date": s.isoformat(), "end_date": e.isoformat(),
            "hourly": ",".join(VARIABLES), "models": "era5", "timezone": "UTC",
        })
        df = hourly_frame(payload)
        df.insert(0, "city_id", city["id"])
        df.to_parquet(path, index=False)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--start", default="1990-01-01")
    p.add_argument("--end", default=None)
    a = p.parse_args()
    start = dt.date.fromisoformat(a.start)
    end = dt.date.fromisoformat(a.end) if a.end else dt.date.today() - dt.timedelta(days=ERA5_LAG_DAYS)
    # Refresh only a current-year chunk that ends before `end` (stale); keep the rest.
    for f in OUT.glob(f"*_{end.year}-*.parquet") if OUT.exists() else []:
        chunk_end = dt.date.fromisoformat(f.stem.rsplit("_", 1)[1])
        if chunk_end < end:
            f.unlink()
    for city in load_cities():
        fetch_city(city, start, end)


if __name__ == "__main__":
    main()
