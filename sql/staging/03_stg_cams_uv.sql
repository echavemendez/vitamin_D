-- CAMS UV (Copernicus). Same time convention as ERA5 in Open-Meteo.
--
-- Cleaning: CAMS contains corrupt blocks (e.g. Oslo and Kristiansand, 13-15 Dec 2022)
-- where UV varies smoothly around 2 by day and night, unrelated to the sun.
-- Rule: if a day has any hour with UVI > 0.5 while the sun is below the horizon,
-- the whole day is dropped (its daylight hours are not reliable either).
CREATE OR REPLACE VIEW staging.cams_uv_hourly AS
WITH uv AS (
    SELECT
        u.city_id,
        u.time                                     AS time_utc,
        (u.time AT TIME ZONE 'UTC')::DATE          AS utc_date,
        greatest(u.uv_index, 0)::DOUBLE            AS uvi,
        greatest(u.uv_index_clear_sky, 0)::DOUBLE  AS uvi_clear,
        s.solar_elevation
    FROM raw.cams_uv u
    JOIN raw.solar_position s USING (city_id, time)
    WHERE u.uv_index IS NOT NULL
),
bad_days AS (
    SELECT DISTINCT city_id, utc_date
    FROM uv
    WHERE solar_elevation < -2 AND uvi > 0.5
)
SELECT uv.city_id, uv.time_utc, uv.uvi, uv.uvi_clear
FROM uv
ANTI JOIN bad_days b USING (city_id, utc_date);
