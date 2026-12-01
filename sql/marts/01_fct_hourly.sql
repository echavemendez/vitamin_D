-- Tabla de hechos por ciudad y hora: clima + sol + UV observado (desde oct-2022).
CREATE OR REPLACE TABLE marts.fct_hourly AS
SELECT
    e.*,
    (e.time_utc AT TIME ZONE 'Europe/Oslo')::DATE  AS local_date,
    u.uvi,
    u.uvi_clear
FROM staging.era5_hourly e
LEFT JOIN staging.cams_uv_hourly u USING (city_id, time_utc);
