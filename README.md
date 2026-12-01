# ☀️ Vitamina D en Noruega

**¿Cuándo puede tu piel producir vitamina D en Noruega, cuánto se pierde por las nubes,
y cómo cubrir el resto con la dieta?**

Proyecto de análisis de datos de punta a punta: ingesta desde APIs públicas, warehouse en
DuckDB modelado con SQL, análisis exploratorio, un modelo de machine learning validado
temporalmente, optimización con programación lineal entera y un dashboard publicado.

<!-- LINK_DASHBOARD -->

## Hallazgos principales

<!-- HALLAZGOS -->

## Cómo está construido

```
APIs públicas ──► data/raw (parquet) ──► DuckDB: raw → staging → marts ──► notebooks
 ERA5 1990-hoy                             (SQL + checks de calidad)        dashboard
 CAMS UV 2022-hoy           modelo de UV ──► reconstrucción 1990-2025 ──┘
 Matvaretabellen            optimizador de dieta (MILP) ─────────────────┘
```

| Capa | Qué demuestra | Dónde |
|---|---|---|
| Ingesta | APIs REST con caché y reintentos ante límites de uso | `src/vitd/ingest/` |
| Warehouse | Modelado en capas, CTEs, funciones de ventana, *gaps-and-islands* | `sql/staging`, `sql/marts` |
| Calidad de datos | Checks SQL que detectaron un bloque corrupto real en CAMS | `sql/checks` |
| Análisis | Calibración de umbrales con datos, climatología, efecto de las nubes | `notebooks/01` |
| Modelado | Baseline físico vs regresión vs gradient boosting, split temporal, importancia por permutación | `notebooks/02`, `src/vitd/uv_model.py` |
| Optimización | Programación lineal entera para un menú semanal | `notebooks/03`, `src/vitd/diet.py` |
| Producto | Dashboard Streamlit con pronóstico en vivo | `app/streamlit_app.py` |

**Stack:** Python · pandas · DuckDB/SQL · scikit-learn · SciPy · pvlib · Plotly · Streamlit · pytest

## Datos

| Fuente | Qué aporta | Período |
|---|---|---|
| [ERA5](https://open-meteo.com/en/docs/historical-weather-api) vía Open-Meteo | Radiación, nubosidad, horas de sol (horario) | 1990 → hoy |
| [CAMS](https://open-meteo.com/en/docs/air-quality-api) vía Open-Meteo | Índice UV con y sin nubes (horario) | oct-2022 → hoy |
| [Matvaretabellen](https://www.matvaretabellen.no/) | Vitamina D, calorías y porciones de 2.121 alimentos | — |
| pvlib (SPA) | Posición solar | calculada |

## Reproducir

```bash
python -m venv .venv && .venv/Scripts/activate      # (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt && pip install -e .

python -m vitd.ingest.uv            # UV de CAMS
python -m vitd.ingest.open_meteo    # ERA5 1990-hoy (tarda: la API limita el uso)
python -m vitd.ingest.matvare       # alimentos
python -m vitd.db                   # construye el warehouse y corre los checks
python -m vitd.uv_model --backcast  # entrena, evalúa y reconstruye el UV
python -m vitd.db                   # reconstruye los marts con el backcast
python -m vitd.export               # tablas pequeñas para el dashboard

pytest
streamlit run app/streamlit_app.py
```

## Limitaciones

- **No es consejo médico.** Los umbrales (sol ≥ 45°, UV ≥ 3) son aproximaciones de salud
  pública; la síntesis real depende del tipo de piel, la edad, la ropa y el tiempo al sol.
- El UV de CAMS es un producto de modelo (reanálisis/pronóstico), no una medición en el
  suelo. Validarlo contra la red de medición de NILU/DSA es un siguiente paso natural.
- El modelo no usa el ozono de cada año (solo su ciclo estacional medio), así que la
  reconstrucción no capta cambios de ozono entre años.
- La lista de "alimentos comunes" del optimizador es una selección manual (`config/foods_common.yaml`).
