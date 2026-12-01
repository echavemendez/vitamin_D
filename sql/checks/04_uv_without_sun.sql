-- Meaningful UV with the sun below the horizon would indicate a time misalignment between sources.
SELECT city_id, time_utc, solar_elev_deg, uvi
FROM marts.fct_hourly
WHERE solar_elev_deg < -2 AND uvi > 0.5;
