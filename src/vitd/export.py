"""Exporta los marts que usa el dashboard a parquet pequeños (data/processed/).

El warehouse completo (~millones de filas horarias) no se sube al repo; la app
publicada solo necesita estas tablas agregadas.

Uso:
    python -m vitd.export
"""
from vitd.config import DATA_PROCESSED
from vitd.db import connect

TABLES = {
    "cities": "SELECT * FROM staging.cities",
    "daily_city": """
        SELECT city_id, local_date, max_elev_deg, daylight_h, sunshine_h, cloud_day_pct,
               uvi_max, uv3_h, uv3_clear_h, has_uv
        FROM marts.daily_city""",
    "monthly_climatology": "SELECT * FROM marts.monthly_climatology",
    "synthesis_window": "SELECT * FROM marts.synthesis_window",
    "yearly_synthesis": "SELECT * FROM marts.yearly_synthesis",
    "foods": "SELECT * FROM staging.foods",
}


def main():
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    with connect(read_only=True) as con:
        for name, sql in TABLES.items():
            path = DATA_PROCESSED / f"{name}.parquet"
            con.execute(f"COPY ({sql}) TO '{path.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
            n = con.execute(f"SELECT count(*) FROM '{path.as_posix()}'").fetchone()[0]
            print(f"  {name}: {n:,} filas")


if __name__ == "__main__":
    main()
