"""Dashboard: vitamin D and sunlight in Norway.

Run:  streamlit run app/streamlit_app.py
Reads only data/processed/*.parquet (written by `python -m vitd.export`) and the
live Open-Meteo forecast.
"""
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from vitd import solar  # noqa: E402
from vitd.diet import COVERED, OPTIMAL, SCENARIOS, plan_week, prepare_foods  # noqa: E402
from vitd.viz import CATEGORICAL, MONTHS, SEQ_SCALE, TEXT_2, city_colors  # noqa: E402

PROCESSED = ROOT / "data" / "processed"

st.set_page_config(page_title="Vitamin D in Norway", layout="wide")


# ------------------------------------------------------------------ data

@st.cache_data
def load(name: str) -> pd.DataFrame:
    return pd.read_parquet(PROCESSED / f"{name}.parquet")


@st.cache_data(ttl=3600)
def forecast(lat: float, lon: float) -> pd.DataFrame:
    r = requests.get("https://api.open-meteo.com/v1/forecast", params={
        "latitude": lat, "longitude": lon, "forecast_days": 3, "timezone": "Europe/Oslo",
        "hourly": "uv_index,uv_index_clear_sky,cloud_cover",
    }, timeout=30)
    r.raise_for_status()
    df = pd.DataFrame(r.json()["hourly"])
    df["time"] = pd.to_datetime(df["time"])
    return df


def next_synthesis_date(lat: float, today: date) -> date | None:
    """Next day on which the noon sun exceeds ELEV_EFFECTIVE (within 366 days)."""
    days = pd.date_range(today, periods=366, freq="D")
    ok = days[solar.noon_elevation(days.day_of_year, lat) >= solar.ELEV_EFFECTIVE]
    return ok[0].date() if len(ok) else None


cities = load("cities").sort_values("lat").reset_index(drop=True)
colors = city_colors(cities["city_name"].tolist())

st.title("Vitamin D in Norway")
st.caption(
    "When can your skin make vitamin D, and how do you cover it through diet when it cannot? "
    "Data: ERA5 and CAMS (Copernicus) via Open-Meteo, Matvaretabellen. Not medical advice."
)

city_name = st.selectbox("City", cities["city_name"], index=int((cities["city_id"] == "oslo").idxmax()))
city = cities[cities["city_name"] == city_name].iloc[0]

tab_today, tab_map, tab_clim, tab_diet = st.tabs(["Today", "Map", "Climatology", "Diet"])

# ------------------------------------------------------------------ Today
with tab_today:
    today = date.today()
    try:
        fc = forecast(city["lat"], city["lon"])
    except requests.RequestException:
        fc = None
        st.warning("The forecast is not available right now.")

    noon_elev = float(solar.noon_elevation(pd.Timestamp(today).day_of_year, city["lat"]))
    nxt = next_synthesis_date(city["lat"], today)

    c1, c2, c3 = st.columns(3)
    if fc is not None:
        fc_today = fc[fc["time"].dt.date == today]
        c1.metric("Max UV index today", f"{fc_today['uv_index'].max():.1f}")
        c2.metric("Hours with UV >= 3 today", int((fc_today["uv_index"] >= 3).sum()))
    c3.metric("Noon solar elevation", f"{noon_elev:.0f}°")

    if noon_elev >= solar.ELEV_EFFECTIVE:
        st.success("Synthesis season: under clear skies, 15-30 min of midday sun on face and arms "
                   "produces vitamin D.")
    elif nxt:
        st.info(f"**Vitamin D winter.** The sun does not rise high enough (it needs ~45°). "
                f"Effective synthesis returns around **{nxt:%d %b %Y}** "
                f"({(nxt - today).days} days). Until then: diet or supplement (see *Diet*).")
    else:
        st.info("At this latitude the sun never reaches 45°: synthesis is always slow.")

    if fc is not None:
        fig = go.Figure()
        fig.add_scatter(x=fc["time"], y=fc["uv_index_clear_sky"], name="Clear sky",
                        line=dict(color=TEXT_2, dash="dot"))
        fig.add_scatter(x=fc["time"], y=fc["uv_index"], name="Forecast", line=dict(color=CATEGORICAL[0]))
        fig.add_hline(y=3, line=dict(color="#999", width=1), annotation_text="UV 3: useful synthesis",
                      annotation_position="top left")
        fig.update_layout(title=f"UV index, next 3 days - {city_name}", hovermode="x unified",
                          yaxis_title="UV index", height=380, legend=dict(orientation="h", y=1.12))
        st.plotly_chart(fig, use_container_width=True)

# ------------------------------------------------------------------ Map
with tab_map:
    yearly = load("yearly_synthesis")
    modeled = (yearly[yearly["complete_year"] & (yearly["yr"] >= 1995)]
               .groupby("city_id")[["uv3_days", "uv3_hours"]].mean().reset_index())
    m = cities.merge(modeled, on="city_id", how="left")
    m["no_synth_days"] = 365 - m["uv3_days"]

    left, right = st.columns([3, 2])
    with left:
        fig = go.Figure(go.Scattermap(
            lat=m["lat"], lon=m["lon"], mode="markers+text",
            marker=dict(size=18, color=m["no_synth_days"], colorscale=SEQ_SCALE,
                        colorbar=dict(title="days/year<br>without UV >= 3")),
            text=m["city_name"], textposition="middle right",
            customdata=np.c_[m["no_synth_days"].round(0), m["uv3_hours"].round(0)],
            hovertemplate="<b>%{text}</b><br>%{customdata[0]} days/year without any hour of UV >= 3"
                          "<br>%{customdata[1]} hours/year with UV >= 3<extra></extra>",
        ))
        fig.update_layout(map=dict(style="carto-positron", center=dict(lat=67, lon=16), zoom=3.1),
                          height=620, margin=dict(l=0, r=0, t=40, b=0),
                          title="Days per year without effective synthesis (reconstructed UV, 1995-2025)")
        st.plotly_chart(fig, use_container_width=True)
    with right:
        lats = np.arange(50, 81, 0.5)
        fig = go.Figure()
        fig.add_scatter(x=lats, y=solar.synthesis_days(lats), name="Theoretical (sun >= 45°)",
                        line=dict(color=TEXT_2, dash="dot"))
        fig.add_scatter(x=m["lat"], y=m["uv3_days"], mode="markers+text", name="Actual, with clouds",
                        text=m["city_name"], textposition="top right", textfont=dict(size=11),
                        marker=dict(color=CATEGORICAL[0], size=9))
        fig.update_layout(title="Days per year with effective synthesis by latitude",
                          xaxis_title="Latitude (°N)", yaxis_title="days/year", height=620,
                          legend=dict(orientation="h", y=1.08))
        st.plotly_chart(fig, use_container_width=True)
    st.caption("The dotted line is pure astronomy; the dots include clouds. The gap is the effect of weather.")

# ------------------------------------------------------------------ Climatology
with tab_clim:
    clim = load("monthly_climatology")
    cc = clim[clim["city_id"] == city["city_id"]].sort_values("mon")
    month_labels = [MONTHS[i - 1] for i in cc["mon"]]
    fig = go.Figure()
    fig.add_bar(x=month_labels, y=cc["uv3_clear_h"], name="Without clouds", marker_color="#d9d9d9")
    fig.add_bar(x=month_labels, y=cc["uv3_h"], name="Actual (CAMS 2022-2026)", marker_color=CATEGORICAL[0])
    fig.update_layout(title=f"Hours per month with UV >= 3 - {city_name}", barmode="overlay", bargap=0.25,
                      yaxis_title="hours/month", height=380, legend=dict(orientation="h", y=1.12))
    st.plotly_chart(fig, use_container_width=True)

    ys = yearly[(yearly["city_id"] == city["city_id"]) & yearly["complete_year"]].sort_values("yr")
    slope, intercept = np.polyfit(ys["yr"], ys["uv3_hours"], 1)
    fig = go.Figure()
    fig.add_scatter(x=ys["yr"], y=ys["uv3_hours"], name="Hours/year with UV >= 3",
                    mode="lines+markers", line=dict(color=CATEGORICAL[0]))
    fig.add_scatter(x=ys["yr"], y=intercept + slope * ys["yr"], name="Linear trend",
                    line=dict(color=TEXT_2, dash="dash"))
    fig.update_layout(title=f"Hours of effective synthesis per year (reconstructed UV) - {city_name}",
                      yaxis_title="hours/year", height=380, legend=dict(orientation="h", y=1.12))
    st.plotly_chart(fig, use_container_width=True)
    st.caption(f"Trend: {slope * 10:+.0f} hours per decade. UV for 1990-2022 is reconstructed by the model "
               "(see notebooks/02); from Oct 2022 it is CAMS.")

    win = ys.assign(first=pd.to_datetime(ys["first_uv3_day"]).dt.day_of_year,
                    last=pd.to_datetime(ys["last_uv3_day"]).dt.day_of_year)
    if win["first"].notna().any():
        f_med = date(2025, 1, 1) + timedelta(days=int(win["first"].median()) - 1)
        l_med = date(2025, 1, 1) + timedelta(days=int(win["last"].median()) - 1)
        st.metric("Typical synthesis window (median 1990-2025)", f"{f_med:%d %b} - {l_med:%d %b}")

# ------------------------------------------------------------------ Diet
with tab_diet:
    foods_all = load("foods")
    c1, c2, c3, c4 = st.columns(4)
    scenario = c1.selectbox("Diet", list(SCENARIOS))
    target = c2.select_slider("Daily target (µg)", options=[10, 15, 20], value=10,
                              help="Nordic Nutrition Recommendations 2023: 10 µg/day for adults, 20 µg from age 75.")
    supp = c3.select_slider("Daily supplement (µg)", options=[0, 5, 10, 20], value=0,
                            help="One teaspoon of cod liver oil (tran) is about 10 µg.")
    common = c4.toggle("Common foods only", value=True,
                       help="Turn off to see the mathematical optimum over 2,000+ foods.")

    plan = plan_week(prepare_foods(foods_all, scenario, common), target, supp)
    if plan.status == OPTIMAL:
        a, b = st.columns(2)
        a.metric("Vitamin D from diet", f"{plan.weekly_ug / 7:.1f} µg/day")
        b.metric("Calories from these foods", f"{plan.weekly_kcal / 7:.0f} kcal/day")
        show = plan.menu.rename(columns={
            "food_name": "Food", "portion_name": "Portion", "portion_g": "g/portion",
            "portions_week": "Portions/week", "ug_week": "µg/week", "kcal_week": "kcal/week"})
        st.dataframe(show[["Food", "Portion", "g/portion", "Portions/week", "µg/week", "kcal/week"]].round(1),
                     hide_index=True, use_container_width=True)
    elif plan.status == COVERED:
        st.success("The supplement already covers the target.")
    else:
        gap = target - supp - plan.max_achievable_ug_week / 7
        st.warning(f"This diet reaches at most **{plan.max_achievable_ug_week / 7:.1f} µg/day** "
                   f"(with at most 3 portions per food per week). About {gap:.1f} µg/day is missing: "
                   "a supplement is needed in winter.")
    st.caption("Weekly menu that reaches the target with the fewest calories (mixed-integer linear programming). "
               "Source: Matvaretabellen.")
