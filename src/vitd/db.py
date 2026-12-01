"""Construye el warehouse DuckDB: raw (parquet + posición solar) -> staging -> marts.

Uso:
    python -m vitd.db            # reconstruye todo y corre los checks
    python -m vitd.db --checks   # solo checks
"""
import argparse

import duckdb
import pandas as pd

from vitd import solar
from vitd.config import DATA_PROCESSED, DATA_RAW, DB_PATH, SQL_DIR, load_cities


def connect(read_only: bool = False) -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(DB_PATH), read_only=read_only)


def _load_raw(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")
    for name, folder in (("era5", "era5"), ("cams_uv", "cams_uv")):
        con.execute(f"""
            CREATE OR REPLACE TABLE raw.{name} AS
            SELECT * FROM read_parquet('{(DATA_RAW / folder).as_posix()}/*.parquet')
        """)
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.foods AS
        SELECT * FROM read_parquet('{(DATA_RAW / 'matvare' / 'foods.parquet').as_posix()}')
    """)

    # Predicciones del modelo de UV (las genera vitd.uv_model --backcast).
    backcast = DATA_PROCESSED / "uv_backcast.parquet"
    if backcast.exists():
        con.execute(f"CREATE OR REPLACE TABLE raw.uv_backcast AS SELECT * FROM read_parquet('{backcast.as_posix()}')")
    else:
        con.execute("""CREATE OR REPLACE TABLE raw.uv_backcast
                       (city_id VARCHAR, time_utc TIMESTAMPTZ, uvi_hat DOUBLE)""")

    cities = pd.DataFrame(load_cities())  # noqa: F841 (DuckDB lee la variable local)
    con.execute("CREATE OR REPLACE TABLE raw.cities AS SELECT * FROM cities")

    # Posición solar en el centro de cada hora. ERA5 acumula la radiación de la
    # hora previa: el valor de las 12:00 corresponde a 11:00-12:00 -> centro 11:30.
    frames = []
    for c in load_cities():
        times = con.execute(
            "SELECT DISTINCT time FROM raw.era5 WHERE city_id = ? ORDER BY 1", [c["id"]]
        ).df()["time"]
        mid = pd.DatetimeIndex(times) - pd.Timedelta(minutes=30)
        elev = solar.solar_elevation(mid, c["lat"], c["lon"]).to_numpy()
        frames.append(pd.DataFrame({"city_id": c["id"], "time": times, "solar_elevation": elev}))
    solar_df = pd.concat(frames, ignore_index=True)  # noqa: F841
    con.execute("CREATE OR REPLACE TABLE raw.solar_position AS SELECT * FROM solar_df")


def run_sql_folder(con: duckdb.DuckDBPyConnection, folder: str) -> None:
    for path in sorted((SQL_DIR / folder).glob("*.sql")):
        print(f"  {folder}/{path.name}")
        con.execute(path.read_text(encoding="utf-8"))


def run_checks(con: duckdb.DuckDBPyConnection) -> bool:
    ok = True
    for path in sorted((SQL_DIR / "checks").glob("*.sql")):
        bad = con.execute(path.read_text(encoding="utf-8")).df()
        status = "OK" if bad.empty else f"FALLA ({len(bad)} filas)"
        print(f"  [{status}] {path.stem}")
        if not bad.empty:
            print(bad.head().to_string())
            ok = False
    return ok


def build(layers=("staging", "marts")) -> None:
    with connect() as con:
        print("raw")
        _load_raw(con)
        for layer in layers:
            print(layer)
            con.execute(f"CREATE SCHEMA IF NOT EXISTS {layer}")
            run_sql_folder(con, layer)
        print("checks")
        run_checks(con)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--checks", action="store_true")
    a = p.parse_args()
    if a.checks:
        with connect(read_only=True) as con:
            run_checks(con)
    else:
        build()
