"""Hourly UV index from CAMS (Copernicus) via the Open-Meteo Air Quality API.

Available from ~October 2022. Includes uv_index (all-sky) and uv_index_clear_sky.
This is the target variable of the UV model.

Usage:
    python -m vitd.ingest.uv
"""
import datetime as dt

from vitd.config import DATA_RAW, load_cities
from vitd.ingest._http import get_json, hourly_frame

URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
START = dt.date(2022, 10, 1)
OUT = DATA_RAW / "cams_uv"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    end = dt.date.today() - dt.timedelta(days=1)
    for city in load_cities():
        print(f"CAMS UV {city['id']} {START} -> {end}")
        payload = get_json(URL, {
            "latitude": city["lat"], "longitude": city["lon"],
            "start_date": START.isoformat(), "end_date": end.isoformat(),
            "hourly": "uv_index,uv_index_clear_sky", "timezone": "UTC",
        })
        df = hourly_frame(payload)
        df.insert(0, "city_id", city["id"])
        df.to_parquet(OUT / f"{city['id']}.parquet", index=False)


if __name__ == "__main__":
    main()
