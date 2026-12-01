"""HTTP client with retries for the Open-Meteo APIs (free, rate limited)."""
import time

import pandas as pd
import requests

SESSION = requests.Session()
SESSION.headers["User-Agent"] = "vitd-portfolio/0.1"


def get_json(url: str, params: dict, retries: int = 6) -> dict:
    for attempt in range(retries):
        r = SESSION.get(url, params=params, timeout=120)
        if r.status_code == 429:  # rate limited: wait and retry
            wait = 60 * (attempt + 1)
            print(f"  429 rate limit, waiting {wait}s...")
            time.sleep(wait)
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError(f"Too many retries: {url}")


def hourly_frame(payload: dict) -> pd.DataFrame:
    df = pd.DataFrame(payload["hourly"])
    df["time"] = pd.to_datetime(df["time"], utc=True)
    return df
