"""Shared chart style (Plotly).

- Cities are coloured with a sequential blue ramp ordered by latitude
  (south = light, north = dark): there are nine series and latitude is the
  variable that explains the phenomenon, so colour encodes something meaningful.
- Comparisons of 2-3 categories use the first categorical slots.
- One y-axis per chart; quiet axes and grid.
"""
import plotly.graph_objects as go
import plotly.io as pio

CATEGORICAL = ["#257de0", "#f47230", "#00b894"]  # blue, orange, aqua (validated all-pairs)
SEQ_BLUE = ["#9dc8f7", "#84b9f3", "#6aabf1", "#519ced", "#338ced",
            "#257de0", "#2370cd", "#1b64be", "#1757ac", "#0f4a96", "#0e3d7e"]
SEQ_SCALE = [[i / (len(SEQ_BLUE) - 1), c] for i, c in enumerate(SEQ_BLUE)]
TEXT, TEXT_2, GRID = "#191919", "#666666", "#e6e6e6"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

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
    """Assign a ramp step to each city by latitude order (south -> north)."""
    n = len(cities_by_lat)
    idx = [round(i * (len(SEQ_BLUE) - 1) / max(n - 1, 1)) for i in range(n)]
    return {c: SEQ_BLUE[i] for c, i in zip(cities_by_lat, idx)}
