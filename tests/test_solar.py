import pandas as pd
import pytest

from vitd import solar

OSLO = (59.913, 10.752)


def test_noon_elevation_oslo_solstices():
    jun21 = pd.Timestamp("2025-06-21").day_of_year
    dec21 = pd.Timestamp("2025-12-21").day_of_year
    assert solar.noon_elevation(jun21, OSLO[0]) == pytest.approx(53.5, abs=0.5)
    assert solar.noon_elevation(dec21, OSLO[0]) == pytest.approx(6.6, abs=0.5)


def test_noon_formula_matches_spa():
    # Mediodía solar en Oslo (~11:17 UTC) el 21 de junio.
    times = pd.date_range("2025-06-21 10:30", "2025-06-21 12:00", freq="1min", tz="UTC")
    spa_max = solar.solar_elevation(times, *OSLO).max()
    approx = solar.noon_elevation(pd.Timestamp("2025-06-21").day_of_year, OSLO[0])
    assert spa_max == pytest.approx(approx, abs=0.5)


def test_synthesis_days_decrease_with_latitude():
    days = solar.synthesis_days([40, 60, 70, 78])
    assert list(days) == sorted(days, reverse=True)
    assert days[-1] == 0  # Svalbard nunca llega a 45°


def test_synthesis_window_oslo_is_summer():
    start, end = solar.synthesis_window(OSLO[0], threshold=45)
    assert start.month in (4, 5) and end.month in (8, 9)
