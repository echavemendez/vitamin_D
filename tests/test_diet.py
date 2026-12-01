import pandas as pd

from vitd.diet import COVERED, INFEASIBLE, OPTIMAL, plan_week

FOODS = pd.DataFrame({
    "food_id": ["a", "b", "c"],
    "food_name": ["Salmon", "Egg", "Milk"],
    "kcal_portion": [300.0, 80.0, 90.0],
    "ug_portion": [10.0, 1.5, 0.8],
})


def test_meets_target_and_caps():
    plan = plan_week(FOODS, target_ug_day=5, max_per_food=3)
    assert plan.status == OPTIMAL
    assert plan.weekly_ug >= 35 - 1e-9
    assert (plan.menu["portions_week"] <= 3).all()


def test_supplement_covers_everything():
    plan = plan_week(FOODS, target_ug_day=10, supplement_ug_day=10)
    assert plan.status == COVERED and plan.menu.empty


def test_infeasible_when_target_too_high():
    plan = plan_week(FOODS, target_ug_day=100, max_per_food=1)
    assert plan.status == INFEASIBLE
    assert plan.max_achievable_ug_week == 10.0 + 1.5 + 0.8
