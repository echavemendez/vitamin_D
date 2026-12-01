"""Solar geometry and vitamin D synthesis thresholds.

Skin produces vitamin D from UVB (~290-315 nm). When the sun is low, light travels
through more atmosphere and ozone absorbs most of the UVB, so solar elevation is
the dominant factor and high latitudes get months without synthesis
(Webb et al., 1988; Engelsen et al., 2005).

Thresholds (calibrated against CAMS 2022-2026 for nine Norwegian cities; see notebooks/01):
- ELEV_EFFECTIVE = 45 deg: the "shadow rule" (if your shadow is longer than you are,
  you make little vitamin D). Under clear skies the UV index reaches 3 in 96 % of
  hours at 45-50 deg elevation, 33 % at 35-40 deg, and never below 30 deg.
  UVI >= 3 corresponds to useful synthesis in ~15-30 min with face and arms exposed.
- ELEV_POSSIBLE = 25 deg: below it the clear-sky UVI is < ~1.5 and synthesis is
  negligible. Between 25 and 45 deg synthesis is slow (long exposures needed).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pvlib

ELEV_EFFECTIVE = 45.0  # degrees
ELEV_POSSIBLE = 25.0   # degrees
UVI_EFFECTIVE = 3.0


def solar_elevation(times_utc: pd.DatetimeIndex, lat: float, lon: float) -> pd.Series:
    """Geometric solar elevation (degrees) for UTC timestamps (NREL SPA via pvlib)."""
    times_utc = pd.DatetimeIndex(times_utc)
    if times_utc.tz is None:
        times_utc = times_utc.tz_localize("UTC")
    pos = pvlib.solarposition.get_solarposition(times_utc, lat, lon)
    return pos["elevation"]


def noon_elevation(day_of_year, lat):
    """Maximum daily solar elevation (solar noon), in degrees. Vectorised.

    elev_max = 90 - |lat - declination|. Error < 0.5 deg against SPA, enough for
    maps and daily climatology.
    """
    doy = np.asarray(day_of_year)
    decl = np.degrees(pvlib.solarposition.declination_spencer71(doy))
    return 90.0 - np.abs(np.asarray(lat) - decl)


def synthesis_days(lat, threshold: float = ELEV_EFFECTIVE, year: int = 2025):
    """Number of days in the year with noon elevation >= threshold."""
    doy = np.arange(1, 366 + (pd.Timestamp(f"{year}-12-31").day_of_year == 366))
    lat = np.atleast_1d(np.asarray(lat, dtype=float))
    elev = noon_elevation(doy[None, :], lat[:, None])
    return (elev >= threshold).sum(axis=1)


def synthesis_window(lat: float, threshold: float = ELEV_EFFECTIVE, year: int = 2025):
    """First and last day of the year on which the noon sun exceeds threshold.

    Returns (None, None) if it never does (e.g. Svalbard at 45 deg).
    """
    dates = pd.date_range(f"{year}-01-01", f"{year}-12-31", freq="D")
    elev = noon_elevation(dates.day_of_year, lat)
    ok = dates[elev >= threshold]
    if len(ok) == 0:
        return None, None
    return ok[0].date(), ok[-1].date()
