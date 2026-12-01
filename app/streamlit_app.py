"""Dashboard: vitamina D y sol en Noruega.

Ejecutar:  streamlit run app/streamlit_app.py
Lee solo data/processed/*.parquet (generados por `python -m vitd.export`) y el
pronóstico en vivo de Open-Meteo.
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
from vitd.diet import SCENARIOS, plan_week, prepare_foods  # noqa: E402
from vitd.viz import CATEGORICAL, MONTHS_ES, SEQ_SCALE, TEXT_2, city_colors  # noqa: E402

PROCESSED = ROOT / "data" / "processed"

st.set_page_config(page_title="Vitamina D en Noruega", page_icon="☀️", layout="wide")


# ------------------------------------------------------------------ datos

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
    """Próximo día en que el sol de mediodía supera ELEV_EFFECTIVE (en los próximos 366 días)."""
    days = pd.date_range(today, periods=366, freq="D")
    ok = days[solar.noon_elevation(days.day_of_year, lat) >= solar.ELEV_EFFECTIVE]
    return ok[0].date() if len(ok) else None


cities = load("cities").sort_values("lat").reset_index(drop=True)
colors = city_colors(cities["city_name"].tolist())

st.title("☀️ Vitamina D en Noruega")
st.caption(
    "¿Cuándo puede tu piel producir vitamina D, y cómo cubrirla con la dieta cuando no? "
    "Datos: ERA5 y CAMS (Copernicus) vía Open-Meteo, Matvaretabellen. No es consejo médico."
)

city_name = st.selectbox("Ciudad", cities["city_name"], index=int((cities["city_id"] == "oslo").idxmax()))
city = cities[cities["city_name"] == city_name].iloc[0]

tab_today, tab_map, tab_clim, tab_diet = st.tabs(["Hoy", "Mapa", "Climatología", "Dieta"])

# ------------------------------------------------------------------ Hoy
with tab_today:
    today = date.today()
    try:
        fc = forecast(city["lat"], city["lon"])
    except requests.RequestException:
        fc = None
        st.warning("No se pudo obtener el pronóstico ahora mismo.")

    noon_elev = float(solar.noon_elevation(pd.Timestamp(today).day_of_year, city["lat"]))
    nxt = next_synthesis_date(city["lat"], today)

    c1, c2, c3 = st.columns(3)
    if fc is not None:
        fc_today = fc[fc["time"].dt.date == today]
        c1.metric("UV máximo hoy", f"{fc_today['uv_index'].max():.1f}")
        c2.metric("Horas con UV ≥ 3 hoy", int((fc_today["uv_index"] >= 3).sum()))
    c3.metric("Altura del sol a mediodía", f"{noon_elev:.0f}°")

    if noon_elev >= solar.ELEV_EFFECTIVE:
        st.success("Temporada de síntesis: con cielo despejado, unos 15-30 min de sol a mediodía "
                   "con brazos y cara al aire producen vitamina D.")
    elif nxt:
        st.info(f"**Invierno de vitamina D.** El sol no sube lo suficiente (necesita ~45°). "
                f"La síntesis efectiva vuelve hacia el **{nxt:%d-%m-%Y}** "
                f"(faltan {(nxt - today).days} días). Mientras tanto: dieta o suplemento → pestaña *Dieta*.")
    else:
        st.info("En esta latitud el sol nunca llega a 45°: la síntesis es siempre lenta.")

    if fc is not None:
        fig = go.Figure()
        fig.add_scatter(x=fc["time"], y=fc["uv_index_clear_sky"], name="Sin nubes",
                        line=dict(color=TEXT_2, dash="dot"))
        fig.add_scatter(x=fc["time"], y=fc["uv_index"], name="Pronóstico", line=dict(color=CATEGORICAL[0]))
        fig.add_hline(y=3, line=dict(color="#999", width=1), annotation_text="UV 3: síntesis útil",
                      annotation_position="top left")
        fig.update_layout(title=f"Índice UV, próximos 3 días · {city_name}", hovermode="x unified",
                          yaxis_title="Índice UV", height=380, legend=dict(orientation="h", y=1.12))
        st.plotly_chart(fig, use_container_width=True)

# ------------------------------------------------------------------ Mapa
with tab_map:
    yearly = load("yearly_synthesis")
    modeled = (yearly[yearly["complete_year"] & (yearly["yr"] >= 1995)]
               .groupby("city_id")[["uv3_days", "uv3_hours"]].mean().reset_index())
    m = cities.merge(modeled, on="city_id", how="left")
    m["astro_days"] = solar.synthesis_days(m["lat"].to_numpy())
    m["no_synth_days"] = 365 - m["uv3_days"]

    left, right = st.columns([3, 2])
    with left:
        fig = go.Figure(go.Scattermap(
            lat=m["lat"], lon=m["lon"], mode="markers+text",
            marker=dict(size=18, color=m["no_synth_days"], colorscale=SEQ_SCALE,
                        colorbar=dict(title="días/año<br>sin UV ≥ 3")),
            text=m["city_name"], textposition="middle right",
            customdata=np.c_[m["no_synth_days"].round(0), m["uv3_hours"].round(0)],
            hovertemplate="<b>%{text}</b><br>%{customdata[0]} días/año sin ninguna hora con UV ≥ 3"
                          "<br>%{customdata[1]} horas/año con UV ≥ 3<extra></extra>",
        ))
        fig.update_layout(map=dict(style="carto-positron", center=dict(lat=67, lon=16), zoom=3.1),
                          height=620, margin=dict(l=0, r=0, t=40, b=0),
                          title="Días al año sin síntesis efectiva (UV reconstruido, 1995-2025)")
        st.plotly_chart(fig, use_container_width=True)
    with right:
        lats = np.arange(50, 81, 0.5)
        fig = go.Figure()
        fig.add_scatter(x=lats, y=solar.synthesis_days(lats), name="Teórico (sol ≥ 45°)",
                        line=dict(color=TEXT_2, dash="dot"))
        fig.add_scatter(x=m["lat"], y=m["uv3_days"], mode="markers+text", name="Real, con nubes",
                        text=m["city_name"], textposition="top right", textfont=dict(size=11),
                        marker=dict(color=CATEGORICAL[0], size=9))
        fig.update_layout(title="Días al año con síntesis efectiva según latitud",
                          xaxis_title="Latitud (°N)", yaxis_title="días/año", height=620,
                          legend=dict(orientation="h", y=1.08))
        st.plotly_chart(fig, use_container_width=True)
    st.caption("La línea punteada es pura astronomía; los puntos incluyen nubes. "
               "La diferencia es el efecto del clima.")

# ------------------------------------------------------------------ Climatología
with tab_clim:
    clim = load("monthly_climatology")
    cc = clim[clim["city_id"] == city["city_id"]].sort_values("mon")
    fig = go.Figure()
    fig.add_bar(x=[MONTHS_ES[i - 1] for i in cc["mon"]], y=cc["uv3_clear_h"], name="Si no hubiera nubes",
                marker_color="#d9d9d9")
    fig.add_bar(x=[MONTHS_ES[i - 1] for i in cc["mon"]], y=cc["uv3_h"], name="Real (CAMS 2022-2026)",
                marker_color=CATEGORICAL[0])
    fig.update_layout(title=f"Horas al mes con UV ≥ 3 · {city_name}", barmode="overlay", bargap=0.25,
                      yaxis_title="horas/mes", height=380, legend=dict(orientation="h", y=1.12))
    st.plotly_chart(fig, use_container_width=True)

    ys = yearly[(yearly["city_id"] == city["city_id"]) & yearly["complete_year"]].sort_values("yr")
    slope, intercept = np.polyfit(ys["yr"], ys["uv3_hours"], 1)
    fig = go.Figure()
    fig.add_scatter(x=ys["yr"], y=ys["uv3_hours"], name="Horas/año con UV ≥ 3",
                    mode="lines+markers", line=dict(color=CATEGORICAL[0]))
    fig.add_scatter(x=ys["yr"], y=intercept + slope * ys["yr"], name="Tendencia lineal",
                    line=dict(color=TEXT_2, dash="dash"))
    fig.update_layout(title=f"Horas de síntesis efectiva por año (UV reconstruido) · {city_name}",
                      yaxis_title="horas/año", height=380, legend=dict(orientation="h", y=1.12))
    st.plotly_chart(fig, use_container_width=True)
    st.caption(f"Tendencia: {slope * 10:+.0f} horas por década. El UV de 1990-2022 está reconstruido con "
               "el modelo (ver notebooks/02); desde oct-2022 es CAMS.")

    win = ys.assign(first=pd.to_datetime(ys["first_uv3_day"]).dt.day_of_year,
                    last=pd.to_datetime(ys["last_uv3_day"]).dt.day_of_year)
    if win["first"].notna().any():
        f_med = date(2025, 1, 1) + timedelta(days=int(win["first"].median()) - 1)
        l_med = date(2025, 1, 1) + timedelta(days=int(win["last"].median()) - 1)
        st.metric("Ventana típica de síntesis (mediana 1990-2025)",
                  f"{f_med.day} {MONTHS_ES[f_med.month - 1]} → {l_med.day} {MONTHS_ES[l_med.month - 1]}")

# ------------------------------------------------------------------ Dieta
with tab_diet:
    foods_all = load("foods")
    c1, c2, c3, c4 = st.columns(4)
    scenario = c1.selectbox("Dieta", list(SCENARIOS))
    target = c2.select_slider("Meta diaria (µg)", options=[10, 15, 20], value=10,
                              help="Recomendación noruega: 10 µg/día adultos, 20 µg desde los 75 años.")
    supp = c3.select_slider("Suplemento diario (µg)", options=[0, 5, 10, 20], value=0,
                            help="Una cucharadita de aceite de hígado de bacalao (tran) ≈ 10 µg.")
    common = c4.toggle("Solo alimentos comunes", value=True,
                       help="Desactívalo para ver el óptimo matemático con los 2000+ alimentos.")

    plan = plan_week(prepare_foods(foods_all, scenario, common), target, supp)
    if plan.status == "óptimo":
        a, b = st.columns(2)
        a.metric("Vitamina D de la dieta", f"{plan.weekly_ug / 7:.1f} µg/día")
        b.metric("Calorías de esos alimentos", f"{plan.weekly_kcal / 7:.0f} kcal/día")
        show = plan.menu.rename(columns={
            "food_name": "Alimento", "portion_name": "Porción", "portion_g": "g/porción",
            "portions_week": "Porciones/semana", "ug_week": "µg/semana", "kcal_week": "kcal/semana"})
        st.dataframe(show[["Alimento", "Porción", "g/porción", "Porciones/semana", "µg/semana", "kcal/semana"]]
                     .round(1), hide_index=True, use_container_width=True)
    elif plan.status == "cubierto por el suplemento":
        st.success("El suplemento ya cubre la meta.")
    else:
        gap = target - supp - plan.max_achievable_ug_week / 7
        st.warning(f"Con esta dieta se llega como máximo a **{plan.max_achievable_ug_week / 7:.1f} µg/día** "
                   f"(con un máximo de 3 porciones por alimento a la semana). Faltan ~{gap:.1f} µg/día: "
                   "en invierno hace falta un suplemento.")
    st.caption("Menú semanal que llega a la meta con las menores calorías posibles (programación lineal entera). "
               "Fuente: Matvaretabellen.")
