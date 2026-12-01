"""Cliente HTTP con reintentos para las APIs de Open-Meteo (gratuitas, con límite de uso)."""
import time

import pandas as pd
import requests

SESSION = requests.Session()
SESSION.headers["User-Agent"] = "vitd-portfolio/0.1"


def get_json(url: str, params: dict, retries: int = 6) -> dict:
    for attempt in range(retries):
        r = SESSION.get(url, params=params, timeout=120)
        if r.status_code == 429:  # límite de peticiones: esperar y reintentar
            wait = 60 * (attempt + 1)
            print(f"  429 rate limit, esperando {wait}s...")
            time.sleep(wait)
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError(f"Demasiados reintentos: {url}")


def hourly_frame(payload: dict) -> pd.DataFrame:
    df = pd.DataFrame(payload["hourly"])
    df["time"] = pd.to_datetime(df["time"], utc=True)
    return df
