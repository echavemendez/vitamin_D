# Vitamin D in Norway

When can skin produce vitamin D in Norway, how much is lost to clouds, and can diet cover the rest?

An end-to-end data project: API ingestion, a DuckDB warehouse modelled in SQL, exploratory
analysis, a temporally validated machine learning model, integer linear programming and a
Streamlit dashboard.

> Status: work in progress.

## Approach

1. **Astronomy.** Above ~50°N the winter sun is too low for UVB to reach the ground, so skin
   makes almost no vitamin D for months [1, 2]. Synthesis days per latitude are computed from
   solar geometry [6, 7], using the 45° "shadow rule" [3], calibrated here against CAMS UV data.
2. **Clouds.** Hourly UV index from CAMS [5] (Oct 2022 to present) measures how much of the
   theoretical synthesis time is lost to weather.
3. **Model.** A gradient boosting model predicts UV from ERA5 [4] radiation and cloud cover,
   is compared against a clear-sky physical baseline on a held-out final year, and is then used
   to reconstruct UV for 1990-2025.
4. **Diet.** A mixed-integer program builds the lowest-calorie weekly menu that meets the Nordic
   recommendation of 10 µg/day [9] from the Norwegian Food Composition Database [10].

## Project structure

| Path | Contents |
|---|---|
| `src/vitd/ingest/` | API clients with caching and rate-limit retries |
| `sql/staging`, `sql/marts` | Warehouse layers: CTEs, window functions, gaps-and-islands |
| `sql/checks/` | Data quality checks (they caught a corrupt CAMS block in Dec 2022) |
| `src/vitd/uv_model.py` | UV model, temporal validation, backcast |
| `src/vitd/diet.py` | Weekly menu optimizer (MILP) |
| `notebooks/` | Analysis: climatology, model, diet |
| `app/` | Streamlit dashboard |

Stack: Python, pandas, DuckDB, SQL, scikit-learn, SciPy, pvlib, Plotly, Streamlit, pytest.

## Reproduce

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt && pip install -e .

python -m vitd.ingest.uv             # CAMS UV
python -m vitd.ingest.open_meteo     # ERA5 1990-present (slow: the API is rate limited)
python -m vitd.ingest.matvare        # food composition
python -m vitd.db                    # build the warehouse and run the checks
python -m vitd.uv_model --backcast   # train, evaluate, reconstruct UV
python -m vitd.db && python -m vitd.export

pytest
streamlit run app/streamlit_app.py
```

## Limitations

- Not medical advice. The thresholds (sun >= 45°, UV index >= 3) are public-health
  approximations; actual synthesis depends on skin type, age, clothing and exposure time [3].
- CAMS UV is model output, not a ground measurement.
- The model sees ozone only through its mean seasonal cycle, so the reconstruction does not
  capture year-to-year ozone changes.
- The optimizer's default list of common foods is a manual selection (`config/foods_common.yaml`).

## References

1. Webb AR, Kline L, Holick MF. Influence of season and latitude on the cutaneous synthesis of
   vitamin D3. *J Clin Endocrinol Metab*. 1988;67(2):373-378. https://doi.org/10.1210/jcem-67-2-373
2. Engelsen O, Brustad M, Aksnes L, Lund E. Daily duration of vitamin D synthesis in human skin
   with relation to latitude, total ozone, altitude, ground cover, aerosols and cloud thickness.
   *Photochem Photobiol*. 2005;81(6):1287-1290. https://doi.org/10.1562/2004-11-19-RN-375
3. Webb AR, Engelsen O. Calculated ultraviolet exposure levels for a healthy vitamin D status.
   *Photochem Photobiol*. 2006;82(6):1697-1703. https://doi.org/10.1562/2006-09-01-RA-670
4. Hersbach H, et al. The ERA5 global reanalysis. *Q J R Meteorol Soc*. 2020;146(730):1999-2049.
   https://doi.org/10.1002/qj.3803
5. Inness A, et al. The CAMS reanalysis of atmospheric composition. *Atmos Chem Phys*.
   2019;19(6):3515-3556. https://doi.org/10.5194/acp-19-3515-2019
6. Reda I, Andreas A. Solar position algorithm for solar radiation applications. *Sol Energy*.
   2004;76(5):577-589. https://doi.org/10.1016/j.solener.2003.12.003
7. Anderson KS, et al. pvlib python: 2023 project update. *J Open Source Softw*. 2023;8(92):5994.
   https://doi.org/10.21105/joss.05994
8. Zippenfenig P. Open-Meteo.com Weather API [software]. Zenodo. https://doi.org/10.5281/zenodo.7970649
9. Blomhoff R, et al. *Nordic Nutrition Recommendations 2023*. Copenhagen: Nordic Council of
   Ministers; 2023. https://doi.org/10.6027/nord2023-003
10. Norwegian Food Safety Authority. *Matvaretabellen: the Norwegian Food Composition Database*.
    https://www.matvaretabellen.no (accessed 1 Dec 2026).

ERA5 and CAMS data are provided by the Copernicus Climate Change Service and the Copernicus
Atmosphere Monitoring Service, accessed through Open-Meteo [8] under CC BY 4.0.
