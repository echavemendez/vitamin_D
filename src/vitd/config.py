"""Rutas y configuración compartida del proyecto."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
SQL_DIR = ROOT / "sql"
DB_PATH = ROOT / "data" / "warehouse.duckdb"


def load_cities() -> list[dict]:
    with open(ROOT / "config" / "cities.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)["cities"]
