"""Matvaretabellen (tabla oficial noruega de composición de alimentos).

Uso:
    python -m vitd.ingest.matvare
"""
import json

import pandas as pd

from vitd.config import DATA_RAW
from vitd.ingest._http import SESSION

BASE = "https://www.matvaretabellen.no/api/en"
OUT = DATA_RAW / "matvare"
NUTRIENTS = {"Vit D": "vitd_ug", "Protein": "protein_g", "Fett": "fat_g", "Karbo": "carbs_g"}
PORTION_PREFERENCE = ("portion", "serving", "fillet", "piece", "slice", "unit", "dl", "tablespoon")


def _download(name: str) -> dict:
    path = OUT / f"{name}_en.json"
    if not path.exists():
        r = SESSION.get(f"{BASE}/{name}.json", timeout=180)
        r.raise_for_status()
        path.write_bytes(r.content)
    return json.loads(path.read_text(encoding="utf-8"))


def _portion_g(portions: list[dict]) -> tuple[float | None, str | None]:
    """Elige la porción más representativa (en gramos) de las que trae el alimento."""
    grams = [p for p in portions if p.get("unit") == "g" and p.get("quantity")]
    for pref in PORTION_PREFERENCE:
        for p in grams:
            if pref in p.get("portionName", "").lower():
                return float(p["quantity"]), p["portionName"]
    return (float(grams[0]["quantity"]), grams[0]["portionName"]) if grams else (None, None)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    foods = _download("foods")["foods"]
    groups = {g["foodGroupId"]: g["name"] for g in _download("food-groups")["foodGroups"]}

    rows = []
    for f in foods:
        c = {k["nutrientId"]: k.get("quantity") for k in f["constituents"]}
        portion_g, portion_name = _portion_g(f.get("portions", []))
        gid = f["foodGroupId"]
        top = gid.split(".")[0]
        rows.append({
            "food_id": f["foodId"],
            "food_name": f["foodName"],
            "group_id": gid,
            "group_name": groups.get(gid),
            "top_group_id": top,
            "top_group_name": groups.get(top),
            "kcal_100g": (f.get("calories") or {}).get("quantity"),
            **{col: c.get(nid) for nid, col in NUTRIENTS.items()},
            "portion_g": portion_g,
            "portion_name": portion_name,
            "uri": f.get("uri"),
        })
    df = pd.DataFrame(rows)
    df.to_parquet(OUT / "foods.parquet", index=False)
    print(f"{len(df)} alimentos -> {OUT / 'foods.parquet'}")


if __name__ == "__main__":
    main()
