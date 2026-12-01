"""Índice UV por hora de CAMS (Copernicus), vía Open-Meteo Air Quality API.

Disponible desde ~octubre 2022. Incluye uv_index (con nubes) y uv_index_clear_sky.
Es la variable objetivo del modelo de UV.

Uso:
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
