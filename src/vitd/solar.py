"""Geometría solar y reglas de síntesis de vitamina D.

La piel produce vitamina D con UVB (~290-315 nm). Cuando el sol está bajo, la luz
recorre más atmósfera y el ozono absorbe casi todo el UVB. Por eso la elevación
solar es el factor dominante, y en latitudes altas hay meses sin síntesis.

Umbrales (calibrados con CAMS 2022-2026, 9 ciudades noruegas; ver notebooks/01):
- ELEV_EFFECTIVE = 45°: regla clásica "de la sombra" (si tu sombra es más larga que
  tú, produces poca vitamina D). Con cielo despejado, el UVI llega a 3 en el 96 % de
  las horas con elevación de 45-50°, en el 33 % a 35-40° y nunca por debajo de 30°.
  UVI >= 3 equivale a una síntesis útil en ~15-30 min con brazos y cara expuestos.
- ELEV_POSSIBLE = 25°: por debajo, el UVI de cielo despejado es < ~1.5 y la síntesis
  es despreciable. Entre 25° y 45° hay síntesis lenta (exposiciones largas).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pvlib

ELEV_EFFECTIVE = 45.0  # grados
ELEV_POSSIBLE = 25.0   # grados
UVI_EFFECTIVE = 3.0


def solar_elevation(times_utc: pd.DatetimeIndex, lat: float, lon: float) -> pd.Series:
    """Elevación solar geométrica (grados) para instantes en UTC."""
    times_utc = pd.DatetimeIndex(times_utc)
    if times_utc.tz is None:
        times_utc = times_utc.tz_localize("UTC")
    pos = pvlib.solarposition.get_solarposition(times_utc, lat, lon)
    return pos["elevation"]


def noon_elevation(day_of_year, lat):
    """Elevación máxima del día (mediodía solar), en grados. Vectorizado.

    elev_max = 90 - |lat - declinación|. Error < 0.5° frente a SPA, suficiente
    para mapas y climatología diaria.
    """
    doy = np.asarray(day_of_year)
    decl = np.degrees(pvlib.solarposition.declination_spencer71(doy))
    return 90.0 - np.abs(np.asarray(lat) - decl)


def synthesis_days(lat, threshold: float = ELEV_EFFECTIVE, year: int = 2025):
    """Número de días del año con elevación de mediodía >= threshold."""
    doy = np.arange(1, 366 + (pd.Timestamp(f"{year}-12-31").day_of_year == 366))
    lat = np.atleast_1d(np.asarray(lat, dtype=float))
    elev = noon_elevation(doy[None, :], lat[:, None])
    return (elev >= threshold).sum(axis=1)


def synthesis_window(lat: float, threshold: float = ELEV_EFFECTIVE, year: int = 2025):
    """Primer y último día del año en que el sol supera threshold a mediodía.

    Devuelve (None, None) si nunca lo supera (p. ej. Svalbard con 45°).
    """
    dates = pd.date_range(f"{year}-01-01", f"{year}-12-31", freq="D")
    elev = noon_elevation(dates.day_of_year, lat)
    ok = dates[elev >= threshold]
    if len(ok) == 0:
        return None, None
    return ok[0].date(), ok[-1].date()
