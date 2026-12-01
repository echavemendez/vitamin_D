"""Optimizador de menú semanal para cubrir la vitamina D con la dieta.

Problema (programación lineal entera, MILP):
    variables   n_i ∈ {0, 1, ..., max_por_alimento}  porciones por semana del alimento i
    minimizar   Σ n_i · kcal_porción_i                (llegar a la meta con las menos calorías)
    sujeto a    Σ n_i · µg_porción_i ≥ 7 · (meta_diaria − suplemento_diario)
                Σ n_i ≤ max_porciones_totales          (un menú realista)

El tope por alimento fuerza variedad: sin él, un LP siempre elige un solo alimento.

Meta por defecto: 10 µg/día (recomendación noruega para adultos; 20 µg desde los 75 años).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import yaml
from scipy.optimize import Bounds, LinearConstraint, milp

from vitd.config import ROOT
from vitd.db import connect

SCENARIOS = {  # filtro sobre las columnas booleanas de staging.foods
    "omnívoro": lambda f: pd.Series(True, index=f.index),
    "vegetariano": lambda f: ~f["is_meat_or_fish"],
    "vegano (aprox.)": lambda f: ~f["is_meat_or_fish"] & ~f["is_dairy_or_egg"],
}
MIN_UG_PER_PORTION = 0.5  # ignora alimentos que casi no aportan


@dataclass
class DietPlan:
    status: str
    menu: pd.DataFrame
    weekly_ug: float
    weekly_kcal: float
    target_weekly_ug: float
    max_achievable_ug_week: float  # techo con los alimentos y topes dados


def common_food_ids() -> list[str]:
    with open(ROOT / "config" / "foods_common.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)["common_foods"]


def prepare_foods(foods: pd.DataFrame, scenario: str = "omnívoro", common_only: bool = False) -> pd.DataFrame:
    """Candidatos para el optimizador a partir de staging.foods (DataFrame).

    common_only=True limita a la lista de config/foods_common.yaml.
    """
    f = foods.copy()
    f["kcal_portion"] = f["kcal_100g"] * f["portion_g"] / 100
    f["ug_portion"] = f["vitd_ug_100g"] * f["portion_g"] / 100
    f["is_common"] = f["food_id"].isin(common_food_ids())
    f = f[SCENARIOS[scenario](f) & (f["ug_portion"] >= MIN_UG_PER_PORTION)]
    if common_only:
        f = f[f["is_common"]]
    return f.reset_index(drop=True)


def load_foods(scenario: str = "omnívoro", common_only: bool = False) -> pd.DataFrame:
    with connect(read_only=True) as con:
        foods = con.execute("SELECT * FROM staging.foods").df()
    return prepare_foods(foods, scenario, common_only)


def plan_week(
    foods: pd.DataFrame,
    target_ug_day: float = 10.0,
    supplement_ug_day: float = 0.0,
    max_per_food: int = 3,
    max_total: int = 21,
) -> DietPlan:
    need = max(0.0, 7 * (target_ug_day - supplement_ug_day))
    empty = foods.iloc[0:0].assign(
        portions_week=pd.Series(dtype=int), ug_week=pd.Series(dtype=float), kcal_week=pd.Series(dtype=float)
    )
    ug = foods["ug_portion"].to_numpy()
    kcal = foods["kcal_portion"].to_numpy()
    n = len(foods)
    # Máximo alcanzable: llenar los cupos con los alimentos más ricos en vitamina D.
    best = np.sort(np.repeat(ug, max_per_food))[::-1][:max_total]
    max_ug = float(best.sum())

    if need == 0:
        return DietPlan("cubierto por el suplemento", empty, 0.0, 0.0, need, max_ug)
    if n == 0 or max_ug < need:
        return DietPlan("sin solución factible", empty, 0.0, 0.0, need, max_ug)

    res = milp(
        c=kcal,
        constraints=[
            LinearConstraint(ug[None, :], lb=need, ub=np.inf),
            LinearConstraint(np.ones((1, n)), lb=0, ub=max_total),
        ],
        integrality=np.ones(n),
        bounds=Bounds(0, max_per_food),
    )
    if not res.success:
        return DietPlan("sin solución factible", empty, 0.0, 0.0, need, max_ug)

    menu = foods.assign(portions_week=np.round(res.x).astype(int))
    menu = menu[menu["portions_week"] > 0].copy()
    menu["ug_week"] = menu["portions_week"] * menu["ug_portion"]
    menu["kcal_week"] = menu["portions_week"] * menu["kcal_portion"]
    menu = menu.sort_values("ug_week", ascending=False).reset_index(drop=True)
    return DietPlan("óptimo", menu, menu["ug_week"].sum(), menu["kcal_week"].sum(), need, max_ug)


if __name__ == "__main__":
    for sc in SCENARIOS:
        plan = plan_week(load_foods(sc, common_only=True))
        print(f"\n== {sc} (alimentos comunes): {plan.status} | "
              f"{plan.weekly_ug:.0f}/{plan.target_weekly_ug:.0f} µg/sem, {plan.weekly_kcal:.0f} kcal/sem "
              f"(máx. alcanzable {plan.max_achievable_ug_week / 7:.1f} µg/día)")
        cols = ["food_name", "portion_name", "portion_g", "portions_week", "ug_week", "kcal_week"]
        print(plan.menu[cols].round(1).to_string(index=False))
