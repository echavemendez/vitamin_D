"""Exports the marts used by the dashboard to small parquet files (data/processed/).

The full warehouse (millions of hourly rows) is not committed; the deployed app
only needs these aggregated tables.

Usage:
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
            print(f"  {name}: {n:,} rows")


if __name__ == "__main__":
    main()
