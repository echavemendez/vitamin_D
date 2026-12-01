-- Resumen diario por ciudad.
CREATE OR REPLACE TABLE marts.daily_city AS
SELECT
    city_id,
    local_date,
    max(solar_elev_deg)                                AS max_elev_deg,
    count(*) FILTER (WHERE solar_elev_deg > 0)         AS daylight_h,
    sum(sunshine_h)                                    AS sunshine_h,
    avg(cloud_pct) FILTER (WHERE solar_elev_deg > 0)   AS cloud_day_pct,
    sum(ghi_wm2) / 1000                                AS ghi_kwh_m2,
    max(uvi)                                           AS uvi_max,
    max(uvi_clear)                                     AS uvi_clear_max,
    count(*) FILTER (WHERE uvi >= 3)                   AS uv3_h,        -- horas de síntesis efectiva
    count(*) FILTER (WHERE uvi_clear >= 3)             AS uv3_clear_h,  -- las mismas, sin nubes
    count(uvi) > 0                                     AS has_uv
FROM marts.fct_hourly
GROUP BY ALL;
