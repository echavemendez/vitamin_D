"""Estilo común para todos los gráficos (Plotly).

- Las ciudades se colorean con una rampa secuencial azul ordenada por latitud
  (sur = claro, norte = oscuro): son 9 series y la latitud es la variable que
  explica el fenómeno, así que el color codifica algo con significado.
- Comparaciones de 2-3 categorías usan los primeros slots categóricos.
- Un solo eje Y por gráfico; ejes y grilla discretos.
"""
import plotly.graph_objects as go
import plotly.io as pio

CATEGORICAL = ["#257de0", "#f47230", "#00b894"]  # azul, naranja, aqua (validado all-pairs)
SEQ_BLUE = ["#9dc8f7", "#84b9f3", "#6aabf1", "#519ced", "#338ced",
            "#257de0", "#2370cd", "#1b64be", "#1757ac", "#0f4a96", "#0e3d7e"]
SEQ_SCALE = [[i / (len(SEQ_BLUE) - 1), c] for i, c in enumerate(SEQ_BLUE)]
TEXT, TEXT_2, GRID = "#191919", "#666666", "#e6e6e6"
MONTHS_ES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

pio.templates["vitd"] = go.layout.Template(
    layout=dict(
        font=dict(family="Inter, Segoe UI, Arial, sans-serif", size=13, color=TEXT),
        title=dict(font=dict(size=17), x=0, xanchor="left"),
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        colorway=CATEGORICAL,
        xaxis=dict(gridcolor=GRID, linecolor="#bbbbbb", zeroline=False, tickfont=dict(color=TEXT_2)),
        yaxis=dict(gridcolor=GRID, linecolor="#bbbbbb", zeroline=False, tickfont=dict(color=TEXT_2)),
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color=TEXT_2)),
        hoverlabel=dict(bgcolor="#ffffff", font=dict(color=TEXT)),
        margin=dict(l=60, r=30, t=70, b=50),
    ),
    data=dict(scatter=[go.Scatter(line=dict(width=2), marker=dict(size=8))]),
)
pio.templates.default = "vitd"


def city_colors(cities_by_lat: list[str]) -> dict[str, str]:
    """Asigna un tono de la rampa a cada ciudad según su orden de latitud (sur -> norte)."""
    n = len(cities_by_lat)
    idx = [round(i * (len(SEQ_BLUE) - 1) / max(n - 1, 1)) for i in range(n)]
    return {c: SEQ_BLUE[i] for c, i in zip(cities_by_lat, idx)}
