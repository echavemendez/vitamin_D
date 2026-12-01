"""Genera los notebooks del análisis a partir de celdas definidas aquí.

Así el contenido de los notebooks se versiona como texto (diff legible) y se
regeneran de forma reproducible:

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

pio.renderers.default = "png"  # imágenes estáticas: se ven en GitHub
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
    md("""# 01 · El invierno de vitamina D en Noruega

**Pregunta:** ¿cuántos días al año puede la piel producir vitamina D en distintas
partes de Noruega, y cuánto se pierde por las nubes?

**Datos**
- Posición solar calculada (pvlib, algoritmo SPA).
- UV horario de CAMS (Copernicus), oct-2022 → hoy, vía Open-Meteo.
- Clima horario ERA5, 1990 → hoy.

Todo se carga en DuckDB (`python -m vitd.db`); aquí solo se consultan los marts."""),
    code(SETUP),
    md("""## 1. La astronomía: qué tan alto sube el sol

La síntesis de vitamina D necesita UVB, y el UVB depende sobre todo de la altura del
sol: con el sol bajo, la luz atraviesa más atmósfera y el ozono absorbe casi todo
el UVB."""),
    code("""\
doy = np.arange(1, 366)
dates = pd.Timestamp("2025-01-01") + pd.to_timedelta(doy - 1, unit="D")
fig = go.Figure()
for _, c in cities.iterrows():
    fig.add_scatter(x=dates, y=solar.noon_elevation(doy, c["lat"]), name=c["city_name"],
                    line=dict(color=COLORS[c["city_name"]]))
fig.add_hline(y=solar.ELEV_EFFECTIVE, line=dict(color="#999", dash="dash"),
              annotation_text="45°: síntesis efectiva", annotation_position="top left")
fig.add_hline(y=0, line=dict(color="#bbb", width=1))
fig.update_layout(title="Altura del sol a mediodía a lo largo del año",
                  yaxis_title="grados", xaxis=dict(tickformat="%b"))
show(fig, "01_noon_elevation")"""),
    md("""## 2. Calibrar el umbral con datos

La regla clásica dice "si tu sombra es más larga que tú (sol < 45°), produces poca
vitamina D". ¿Se cumple con los datos de UV de CAMS? Usamos como criterio de
síntesis útil un **índice UV ≥ 3**."""),
    code("""\
calib = con.sql('''
    SELECT floor(solar_elev_deg / 5) * 5          AS elev_bin,
           count(*)                               AS horas,
           avg((uvi_clear >= 3)::INT)             AS frac_cielo_despejado,
           avg((uvi >= 3)::INT)                   AS frac_real
    FROM marts.fct_hourly
    WHERE uvi IS NOT NULL AND solar_elev_deg > 0
    GROUP BY 1 ORDER BY 1
''').df()
fig = go.Figure()
fig.add_scatter(x=calib["elev_bin"] + 2.5, y=calib["frac_cielo_despejado"], name="Cielo despejado",
                line=dict(color=viz.TEXT_2, dash="dot"))
fig.add_scatter(x=calib["elev_bin"] + 2.5, y=calib["frac_real"], name="Real (con nubes)",
                line=dict(color=viz.CATEGORICAL[0]))
fig.add_vline(x=45, line=dict(color="#999", dash="dash"))
fig.update_layout(title="Fracción de horas con UV ≥ 3 según la altura del sol",
                  xaxis_title="altura del sol (°)", yaxis=dict(title="fracción de horas", tickformat=".0%"))
show(fig, "02_threshold_calibration")
calib.round(2)"""),
    md("""## 3. Días con síntesis según la latitud (solo astronomía)"""),
    code("""\
lats = np.arange(55, 81, 0.5)
astro = pd.DataFrame({"lat": lats, "dias_45": solar.synthesis_days(lats),
                      "dias_25": solar.synthesis_days(lats, solar.ELEV_POSSIBLE)})
cities["dias_sol_45"] = solar.synthesis_days(cities["lat"].to_numpy())
cities["ventana"] = [" → ".join(f"{d:%d %b}" if d else "—" for d in solar.synthesis_window(l))
                     for l in cities["lat"]]
cities[["city_name", "lat", "dias_sol_45", "ventana"]]"""),
    md("""## 4. El efecto de las nubes (CAMS, oct-2022 → hoy)

`marts.monthly_climatology` compara las horas con UV ≥ 3 reales y las que habría
sin nubes."""),
    code("""\
clim = con.sql('''
    SELECT city_name, lat, mon, uv3_h, uv3_clear_h, cloud_loss_frac
    FROM marts.monthly_climatology ORDER BY lat, mon
''').df()
z = clim.pivot(index="city_name", columns="mon", values="uv3_h").reindex(cities["city_name"][::-1])
fig = go.Figure(go.Heatmap(z=z.values, x=viz.MONTHS_ES, y=z.index, colorscale=viz.SEQ_SCALE,
                           colorbar=dict(title="horas"), xgap=2, ygap=2,
                           hovertemplate="%{y}, %{x}: %{z:.0f} h<extra></extra>"))
fig.update_layout(title="Horas al mes con UV ≥ 3 (promedio 2022-2026)")
show(fig, "03_uv3_heatmap", height=420)"""),
    code("""\
annual = (clim.groupby(["city_name", "lat"])[["uv3_h", "uv3_clear_h"]].sum().reset_index()
          .sort_values("lat"))
annual["perdida_por_nubes"] = 1 - annual["uv3_h"] / annual["uv3_clear_h"]
annual.round(2)"""),
    md("""## 5. Ventanas de síntesis observadas por año"""),
    code("""\
con.sql('''
    SELECT city_name, yr, first_uv3_day, last_uv3_day, uv3_days, longest_no_uv3_streak
    FROM marts.synthesis_window
    WHERE yr IN (2023, 2024, 2025)
    ORDER BY lat, yr
''').df()"""),
    md("## Conclusiones\n\n_(se completan tras ejecutar)_"),
]

NB02 = [
    md("""# 02 · Modelo de índice UV y reconstrucción 1990-2025

**Por qué un modelo:** CAMS solo tiene UV desde octubre de 2022, pero ERA5 tiene
radiación y nubosidad desde 1990. Si aprendemos `UV = f(sol, radiación, nubes, estación)`
en el período en que hay ambos, podemos reconstruir 35 años de UV y estudiar la
climatología y las tendencias de la síntesis de vitamina D.

**Validación:** split temporal; los últimos 12 meses son el test (nunca se mezclan
horas del futuro en el entrenamiento)."""),
    code(SETUP + """
from sklearn.inspection import permutation_importance
from scipy import stats
from vitd import uv_model
"""),
    code("""\
fitted, results, train, test, cutoff = uv_model.train_and_evaluate()
print(f"Train: {len(train):,} horas diurnas | Test: {len(test):,} horas (desde {cutoff:%Y-%m-%d})")
results.round(3)"""),
    md("""**Lectura:** el baseline físico solo mira la posición del sol (como una app que
ignora el pronóstico del tiempo). Cuando dice "hay UV ≥ 3", la precisión indica qué
fracción de esas veces era cierta."""),
    code("""\
gb = fitted["Gradient boosting"]
test = test.assign(pred=np.clip(gb.predict(test[uv_model.FEATURES]), 0, None),
                   base=fitted["Física (cielo despejado)"].predict(test[uv_model.FEATURES]))
test["mes"] = pd.to_datetime(test["time_utc"]).dt.month
season = (test.groupby("mes")
          .apply(lambda g: pd.Series({"MAE modelo": (g.pred - g.uvi).abs().mean(),
                                      "MAE baseline": (g.base - g.uvi).abs().mean(),
                                      "UV medio": g.uvi.mean()}), include_groups=False))
season.round(2)"""),
    code("""\
fig = go.Figure(go.Histogram2d(x=test["uvi"], y=test["pred"], nbinsx=60, nbinsy=60,
                               colorscale=viz.SEQ_SCALE, colorbar=dict(title="horas")))
fig.add_scatter(x=[0, 7], y=[0, 7], mode="lines", line=dict(color="#666", dash="dash"), showlegend=False)
fig.update_layout(title="Test: UV observado (CAMS) vs predicho", xaxis_title="observado",
                  yaxis_title="predicho")
show(fig, "04_pred_vs_obs", width=620, height=560)"""),
    code("""\
imp = permutation_importance(gb, test[uv_model.FEATURES].sample(20000, random_state=0),
                             test.loc[test.sample(20000, random_state=0).index, "uvi"],
                             n_repeats=5, random_state=0, scoring="neg_mean_absolute_error")
imp_df = (pd.DataFrame({"feature": uv_model.FEATURES, "importancia": imp.importances_mean})
          .sort_values("importancia"))
fig = go.Figure(go.Bar(x=imp_df["importancia"], y=imp_df["feature"], orientation="h",
                       marker_color=viz.CATEGORICAL[0]))
fig.update_layout(title="Importancia por permutación (aumento del MAE al desordenar la variable)",
                  xaxis_title="Δ MAE")
show(fig, "05_importance", height=450)"""),
    md("""## Reconstrucción 1990-2025

Se reentrena el modelo con todos los datos y se aplica a todas las horas diurnas de
ERA5 (`python -m vitd.uv_model --backcast`). El resultado está en
`marts.yearly_synthesis`."""),
    code("""\
ys = con.sql('''
    SELECT city_name, lat, yr, uv3_hours, uv3_days, first_uv3_day, last_uv3_day
    FROM marts.yearly_synthesis WHERE complete_year ORDER BY lat, yr
''').df()
fig = go.Figure()
for name, g in ys.groupby("city_name", sort=False):
    fig.add_scatter(x=g["yr"], y=g["uv3_hours"], name=name, line=dict(color=COLORS[name]))
fig.update_layout(title="Horas al año con UV ≥ 3 (reconstruidas)", yaxis_title="horas/año")
show(fig, "06_backcast_years")"""),
    code("""\
rows = []
for name, g in ys.groupby("city_name", sort=False):
    r = stats.linregress(g["yr"], g["uv3_hours"])
    rows.append({"ciudad": name, "horas/año (media)": g["uv3_hours"].mean(),
                 "días/año (media)": g["uv3_days"].mean(),
                 "tendencia (h/década)": r.slope * 10, "p-valor": r.pvalue})
trends = pd.DataFrame(rows)
trends.round(3)"""),
    md("""**Advertencia:** la reconstrucción hereda los supuestos del modelo. En particular,
el ozono no es una variable de entrada: el modelo usa su ciclo estacional medio
(a través del día del año), así que no capta cambios de ozono entre años.
Las tendencias reflejan sobre todo cambios de nubosidad y radiación en ERA5."""),
    md("## Conclusiones\n\n_(se completan tras ejecutar)_"),
]

NB03 = [
    md("""# 03 · Cubrir la vitamina D con la dieta

Durante el invierno de vitamina D (ver notebook 01) la piel no produce casi nada.
¿Se puede llegar a la recomendación noruega (10 µg/día) solo con comida?

**Método:** programación lineal entera (`scipy.optimize.milp`) sobre la tabla oficial
Matvaretabellen. Variables: porciones por semana de cada alimento (máx. 3 por
alimento, 21 en total). Objetivo: llegar a 70 µg/semana con las menores calorías."""),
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
fig.update_layout(title="Alimentos comunes: µg de vitamina D por cada 100 kcal", xaxis_title="µg / 100 kcal",
                  margin=dict(l=320))
show(fig, "07_foods_density", height=520)"""),
    md("## Óptimo matemático vs menú realista"),
    code("""\
cols = ["food_name", "portion_name", "portions_week", "ug_week", "kcal_week"]
for common in (False, True):
    p = diet.plan_week(diet.prepare_foods(foods, "omnívoro", common))
    print(f"\\n{'Alimentos comunes' if common else 'Todos los alimentos'}: "
          f"{p.weekly_ug/7:.1f} µg/día con {p.weekly_kcal/7:.0f} kcal/día")
    print(p.menu[cols].round(1).to_string(index=False))"""),
    md("## Escenarios: tipo de dieta × suplemento"),
    code("""\
rows = []
for sc in diet.SCENARIOS:
    for supp in (0, 5, 10):
        p = diet.plan_week(diet.prepare_foods(foods, sc, common_only=True), 10, supp)
        rows.append({"dieta": sc, "suplemento µg/día": supp, "estado": p.status,
                     "kcal/día": round(p.weekly_kcal / 7),
                     "máx. alcanzable con comida µg/día": round(p.max_achievable_ug_week / 7, 1)})
pd.DataFrame(rows)"""),
    md("## Conclusiones\n\n_(se completan tras ejecutar)_"),
]


def write(name, cells):
    nb = nbf.v4.new_notebook()
    nb["cells"] = cells
    nb["metadata"]["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
    nbf.write(nb, HERE / name)


if __name__ == "__main__":
    write("01_eda_climatologia.ipynb", NB01)
    write("02_modelo_uv.ipynb", NB02)
    write("03_dieta.ipynb", NB03)
    print("ok")
