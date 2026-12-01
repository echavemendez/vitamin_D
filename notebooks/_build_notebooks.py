"""Generates the analysis notebooks from the cells defined here.

Notebook content is versioned as plain text (readable diffs) and regenerated
reproducibly:

    python notebooks/_build_notebooks.py
    jupyter nbconvert --to notebook --execute --inplace notebooks/0*.ipynb
"""
from pathlib import Path

import nbformat as nbf

HERE = Path(__file__).parent

SETUP = """\
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio

from vitd import solar, viz
from vitd.config import ROOT
from vitd.db import connect

pio.renderers.default = "png"  # static images render on GitHub
IMG = ROOT / "docs" / "img"
con = connect(read_only=True)
cities = con.sql("SELECT * FROM staging.cities ORDER BY lat").df()
COLORS = viz.city_colors(cities["city_name"].tolist())

def show(fig, name=None, width=900, height=450):
    fig.update_layout(width=width, height=height)
    if name:
        fig.write_image(IMG / f"{name}.png", scale=2)
    fig.show()
"""


def md(s):
    return nbf.v4.new_markdown_cell(s)


def code(s):
    return nbf.v4.new_code_cell(s)


NB01 = [
    md("""# 01 - The vitamin D winter in Norway

**Question:** on how many days a year can skin produce vitamin D across Norway,
and how much is lost to clouds?

**Data**
- Solar position (pvlib, NREL SPA algorithm).
- Hourly UV index from CAMS (Copernicus), Oct 2022 to present, via Open-Meteo.
- Hourly ERA5 reanalysis, 1990 to present.

Everything is loaded into DuckDB (`python -m vitd.db`); this notebook only queries the marts."""),
    code(SETUP),
    md("""## 1. Astronomy: how high the sun gets

Vitamin D synthesis needs UVB, and UVB depends mostly on solar elevation: with a
low sun, light crosses more atmosphere and ozone absorbs almost all UVB."""),
    code("""\
doy = np.arange(1, 366)
dates = pd.Timestamp("2025-01-01") + pd.to_timedelta(doy - 1, unit="D")
fig = go.Figure()
for _, c in cities.iterrows():
    fig.add_scatter(x=dates, y=solar.noon_elevation(doy, c["lat"]), name=c["city_name"],
                    line=dict(color=COLORS[c["city_name"]]))
fig.add_hline(y=solar.ELEV_EFFECTIVE, line=dict(color="#999", dash="dash"),
              annotation_text="45°: effective synthesis", annotation_position="top left")
fig.add_hline(y=0, line=dict(color="#bbb", width=1))
fig.update_layout(title="Noon solar elevation through the year",
                  yaxis_title="degrees", xaxis=dict(tickformat="%b"))
show(fig, "01_noon_elevation")"""),
    md("""## 2. Calibrating the threshold with data

The classic rule says "if your shadow is longer than you are (sun below 45°), you
make little vitamin D". Does it hold in the CAMS data? Useful synthesis is defined
as a **UV index >= 3**."""),
    code("""\
calib = con.sql('''
    SELECT floor(solar_elev_deg / 5) * 5    AS elev_bin,
           count(*)                         AS hours,
           avg((uvi_clear >= 3)::INT)       AS frac_clear_sky,
           avg((uvi >= 3)::INT)             AS frac_actual
    FROM marts.fct_hourly
    WHERE uvi IS NOT NULL AND solar_elev_deg > 0
    GROUP BY 1 ORDER BY 1
''').df()
fig = go.Figure()
fig.add_scatter(x=calib["elev_bin"] + 2.5, y=calib["frac_clear_sky"], name="Clear sky",
                line=dict(color=viz.TEXT_2, dash="dot"))
fig.add_scatter(x=calib["elev_bin"] + 2.5, y=calib["frac_actual"], name="Actual (with clouds)",
                line=dict(color=viz.CATEGORICAL[0]))
fig.add_vline(x=45, line=dict(color="#999", dash="dash"))
fig.update_layout(title="Share of hours with UV >= 3 by solar elevation",
                  xaxis_title="solar elevation (°)", yaxis=dict(title="share of hours", tickformat=".0%"))
show(fig, "02_threshold_calibration")
calib.round(2)"""),
    md("## 3. Days with synthesis by latitude (astronomy only)"),
    code("""\
cities["days_sun_45"] = solar.synthesis_days(cities["lat"].to_numpy())
cities["window"] = [" - ".join(f"{d:%d %b}" if d else "none" for d in solar.synthesis_window(l))
                    for l in cities["lat"]]
cities[["city_name", "lat", "days_sun_45", "window"]]"""),
    md("""## 4. The effect of clouds (CAMS, Oct 2022 to present)

`marts.monthly_climatology` compares actual hours with UV >= 3 against the hours
there would be without clouds."""),
    code("""\
clim = con.sql('''
    SELECT city_name, lat, mon, uv3_h, uv3_clear_h, cloud_loss_frac
    FROM marts.monthly_climatology ORDER BY lat, mon
''').df()
z = clim.pivot(index="city_name", columns="mon", values="uv3_h").reindex(cities["city_name"][::-1])
fig = go.Figure(go.Heatmap(z=z.values, x=viz.MONTHS, y=z.index, colorscale=viz.SEQ_SCALE,
                           colorbar=dict(title="hours"), xgap=2, ygap=2,
                           hovertemplate="%{y}, %{x}: %{z:.0f} h<extra></extra>"))
fig.update_layout(title="Hours per month with UV >= 3 (mean 2022-2026)")
show(fig, "03_uv3_heatmap", height=420)"""),
    code("""\
annual = (clim.groupby(["city_name", "lat"])[["uv3_h", "uv3_clear_h"]].sum().reset_index()
          .sort_values("lat"))
annual["lost_to_clouds"] = 1 - annual["uv3_h"] / annual["uv3_clear_h"]
annual.round(2)"""),
    md("## 5. Observed synthesis windows by year"),
    code("""\
con.sql('''
    SELECT city_name, yr, first_uv3_day, last_uv3_day, uv3_days, longest_no_uv3_streak
    FROM marts.synthesis_window
    WHERE yr IN (2023, 2024, 2025)
    ORDER BY lat, yr
''').df()"""),
    md("## Conclusions\n\n_(filled in after running)_"),
]

NB02 = [
    md("""# 02 - UV index model and 1990-2025 reconstruction

**Why a model:** CAMS UV only exists from October 2022, but ERA5 has radiation and
cloud cover from 1990. Learning `UV = f(sun, radiation, clouds, season)` over the
overlap lets us reconstruct 35 years of UV and study the climatology and trends of
vitamin D synthesis.

**Validation:** temporal split; the last 12 months are the test set (no future
hours leak into training)."""),
    code(SETUP + """
from sklearn.inspection import permutation_importance
from scipy import stats
from vitd import uv_model
"""),
    code("""\
fitted, results, train, test, cutoff = uv_model.train_and_evaluate()
print(f"Train: {len(train):,} daylight hours | Test: {len(test):,} hours (from {cutoff:%Y-%m-%d})")
results.round(3)"""),
    md("""**Reading:** the physical baseline only uses the sun position (like an app that
ignores the weather forecast). When it says "UV >= 3", precision is the share of
those calls that were right."""),
    code("""\
gb = fitted["Gradient boosting"]
test = test.assign(pred=np.clip(gb.predict(test[uv_model.FEATURES]), 0, None),
                   base=fitted["Physical (clear sky)"].predict(test[uv_model.FEATURES]))
test["month"] = pd.to_datetime(test["time_utc"]).dt.month
season = (test.groupby("month")
          .apply(lambda g: pd.Series({"MAE model": (g.pred - g.uvi).abs().mean(),
                                      "MAE baseline": (g.base - g.uvi).abs().mean(),
                                      "mean UV": g.uvi.mean()}), include_groups=False))
season.round(2)"""),
    code("""\
fig = go.Figure(go.Histogram2d(x=test["uvi"], y=test["pred"], nbinsx=60, nbinsy=60,
                               colorscale=viz.SEQ_SCALE, colorbar=dict(title="hours")))
fig.add_scatter(x=[0, 7], y=[0, 7], mode="lines", line=dict(color="#666", dash="dash"), showlegend=False)
fig.update_layout(title="Test set: observed (CAMS) vs predicted UV", xaxis_title="observed",
                  yaxis_title="predicted")
show(fig, "04_pred_vs_obs", width=620, height=560)"""),
    code("""\
sample = test.sample(20000, random_state=0)
imp = permutation_importance(gb, sample[uv_model.FEATURES], sample["uvi"],
                             n_repeats=5, random_state=0, scoring="neg_mean_absolute_error")
imp_df = (pd.DataFrame({"feature": uv_model.FEATURES, "importance": imp.importances_mean})
          .sort_values("importance"))
fig = go.Figure(go.Bar(x=imp_df["importance"], y=imp_df["feature"], orientation="h",
                       marker_color=viz.CATEGORICAL[0]))
fig.update_layout(title="Permutation importance (increase in MAE when the feature is shuffled)",
                  xaxis_title="Δ MAE")
show(fig, "05_importance", height=450)"""),
    md("""## Reconstruction 1990-2025

The model is refitted on all data and applied to every ERA5 daylight hour
(`python -m vitd.uv_model --backcast`). The result is in `marts.yearly_synthesis`."""),
    code("""\
ys = con.sql('''
    SELECT city_name, lat, yr, uv3_hours, uv3_days, first_uv3_day, last_uv3_day
    FROM marts.yearly_synthesis WHERE complete_year ORDER BY lat, yr
''').df()
fig = go.Figure()
for name, g in ys.groupby("city_name", sort=False):
    fig.add_scatter(x=g["yr"], y=g["uv3_hours"], name=name, line=dict(color=COLORS[name]))
fig.update_layout(title="Hours per year with UV >= 3 (reconstructed)", yaxis_title="hours/year")
show(fig, "06_backcast_years")"""),
    code("""\
rows = []
for name, g in ys.groupby("city_name", sort=False):
    r = stats.linregress(g["yr"], g["uv3_hours"])
    rows.append({"city": name, "hours/year (mean)": g["uv3_hours"].mean(),
                 "days/year (mean)": g["uv3_days"].mean(),
                 "trend (h/decade)": r.slope * 10, "p-value": r.pvalue})
trends = pd.DataFrame(rows)
trends.round(3)"""),
    md("""**Caveat:** the reconstruction inherits the model's assumptions. Ozone is not an
input: the model only sees its mean seasonal cycle (through day of year), so it does
not capture year-to-year ozone changes. Trends mostly reflect changes in ERA5 cloud
cover and radiation."""),
    md("## Conclusions\n\n_(filled in after running)_"),
]

NB03 = [
    md("""# 03 - Covering vitamin D through diet

During the vitamin D winter (see notebook 01) skin produces almost nothing. Can the
Nordic recommendation (10 µg/day) be met with food alone?

**Method:** mixed-integer linear programming (`scipy.optimize.milp`) over the official
Matvaretabellen database. Variables: weekly portions of each food (max 3 per food,
21 in total). Objective: reach 70 µg/week with the fewest calories."""),
    code(SETUP + """
from vitd import diet
"""),
    code("""\
foods = con.sql("SELECT * FROM staging.foods").df()
f = diet.prepare_foods(foods)
f["ug_per_100kcal"] = f["ug_portion"] / f["kcal_portion"] * 100
top = f[f["is_common"]].sort_values("ug_per_100kcal").tail(15)
fig = go.Figure(go.Bar(x=top["ug_per_100kcal"], y=top["food_name"].str.slice(0, 45), orientation="h",
                       marker_color=viz.CATEGORICAL[0]))
fig.update_layout(title="Common foods: µg of vitamin D per 100 kcal", xaxis_title="µg / 100 kcal",
                  margin=dict(l=320))
show(fig, "07_foods_density", height=520)"""),
    md("## Mathematical optimum vs realistic menu"),
    code("""\
cols = ["food_name", "portion_name", "portions_week", "ug_week", "kcal_week"]
for common in (False, True):
    p = diet.plan_week(diet.prepare_foods(foods, "omnivore", common))
    print(f"\\n{'Common foods' if common else 'All foods'}: "
          f"{p.weekly_ug/7:.1f} µg/day with {p.weekly_kcal/7:.0f} kcal/day")
    print(p.menu[cols].round(1).to_string(index=False))"""),
    md("## Scenarios: diet type x supplement"),
    code("""\
rows = []
for sc in diet.SCENARIOS:
    for supp in (0, 5, 10):
        p = diet.plan_week(diet.prepare_foods(foods, sc, common_only=True), 10, supp)
        rows.append({"diet": sc, "supplement µg/day": supp, "status": p.status,
                     "kcal/day": round(p.weekly_kcal / 7),
                     "max from food µg/day": round(p.max_achievable_ug_week / 7, 1)})
pd.DataFrame(rows)"""),
    md("## Conclusions\n\n_(filled in after running)_"),
]


def write(name, cells):
    nb = nbf.v4.new_notebook()
    nb["cells"] = cells
    nb["metadata"]["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
    nbf.write(nb, HERE / name)


if __name__ == "__main__":
    write("01_climatology.ipynb", NB01)
    write("02_uv_model.ipynb", NB02)
    write("03_diet.ipynb", NB03)
    print("ok")
