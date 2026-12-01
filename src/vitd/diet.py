"""Weekly menu optimizer to cover vitamin D through diet.

Problem (mixed-integer linear programming, MILP):
    variables   n_i in {0, 1, ..., max_per_food}     weekly portions of food i
    minimise    sum n_i * kcal_per_portion_i          (reach the target with the fewest calories)
    subject to  sum n_i * ug_per_portion_i >= 7 * (daily_target - daily_supplement)
                sum n_i <= max_total_portions         (a realistic menu)

The per-food cap forces variety: without it, an LP always picks a single food.

Default target: 10 ug/day (Nordic Nutrition Recommendations 2023 for adults;
20 ug from age 75).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import yaml
from scipy.optimize import Bounds, LinearConstraint, milp

from vitd.config import ROOT
from vitd.db import connect

SCENARIOS = {  # filters on the boolean columns of staging.foods
    "omnivore": lambda f: pd.Series(True, index=f.index),
    "vegetarian": lambda f: ~f["is_meat_or_fish"],
    "vegan (approx.)": lambda f: ~f["is_meat_or_fish"] & ~f["is_dairy_or_egg"],
}
MIN_UG_PER_PORTION = 0.5  # ignore foods that contribute almost nothing

OPTIMAL = "optimal"
COVERED = "covered by supplement"
INFEASIBLE = "infeasible"


@dataclass
class DietPlan:
    status: str
    menu: pd.DataFrame
    weekly_ug: float
    weekly_kcal: float
    target_weekly_ug: float
    max_achievable_ug_week: float  # ceiling given the foods and caps


def common_food_ids() -> list[str]:
    with open(ROOT / "config" / "foods_common.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)["common_foods"]


def prepare_foods(foods: pd.DataFrame, scenario: str = "omnivore", common_only: bool = False) -> pd.DataFrame:
    """Optimizer candidates from staging.foods (as a DataFrame).

    common_only=True restricts to the list in config/foods_common.yaml.
    """
    f = foods.copy()
    f["kcal_portion"] = f["kcal_100g"] * f["portion_g"] / 100
    f["ug_portion"] = f["vitd_ug_100g"] * f["portion_g"] / 100
    f["is_common"] = f["food_id"].isin(common_food_ids())
    f = f[SCENARIOS[scenario](f) & (f["ug_portion"] >= MIN_UG_PER_PORTION)]
    if common_only:
        f = f[f["is_common"]]
    return f.reset_index(drop=True)


def load_foods(scenario: str = "omnivore", common_only: bool = False) -> pd.DataFrame:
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
    # Ceiling: fill the caps with the foods richest in vitamin D.
    best = np.sort(np.repeat(ug, max_per_food))[::-1][:max_total]
    max_ug = float(best.sum())

    if need == 0:
        return DietPlan(COVERED, empty, 0.0, 0.0, need, max_ug)
    if n == 0 or max_ug < need:
        return DietPlan(INFEASIBLE, empty, 0.0, 0.0, need, max_ug)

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
        return DietPlan(INFEASIBLE, empty, 0.0, 0.0, need, max_ug)

    menu = foods.assign(portions_week=np.round(res.x).astype(int))
    menu = menu[menu["portions_week"] > 0].copy()
    menu["ug_week"] = menu["portions_week"] * menu["ug_portion"]
    menu["kcal_week"] = menu["portions_week"] * menu["kcal_portion"]
    menu = menu.sort_values("ug_week", ascending=False).reset_index(drop=True)
    return DietPlan(OPTIMAL, menu, menu["ug_week"].sum(), menu["kcal_week"].sum(), need, max_ug)


if __name__ == "__main__":
    for sc in SCENARIOS:
        plan = plan_week(load_foods(sc, common_only=True))
        print(f"\n== {sc} (common foods): {plan.status} | "
              f"{plan.weekly_ug:.0f}/{plan.target_weekly_ug:.0f} ug/week, {plan.weekly_kcal:.0f} kcal/week "
              f"(max achievable {plan.max_achievable_ug_week / 7:.1f} ug/day)")
        cols = ["food_name", "portion_name", "portion_g", "portions_week", "ug_week", "kcal_week"]
        print(plan.menu[cols].round(1).to_string(index=False))
