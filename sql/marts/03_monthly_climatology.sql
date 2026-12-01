-- Monthly climatology per city (mean across years).
CREATE OR REPLACE TABLE marts.monthly_climatology AS
WITH monthly AS (
    SELECT
        city_id,
        year(local_date)    AS yr,
        month(local_date)   AS mon,
        sum(sunshine_h)     AS sunshine_h,
        avg(daylight_h)     AS daylight_h,
        avg(cloud_day_pct)  AS cloud_day_pct,
        sum(uv3_h)          AS uv3_h,
        sum(uv3_clear_h)    AS uv3_clear_h,
        bool_and(has_uv)    AS has_uv
    FROM marts.daily_city
    GROUP BY ALL
)
SELECT
    m.city_id, c.city_name, c.lat, m.mon,
    count(*)                                  AS n_years,
    avg(sunshine_h)                           AS sunshine_h,
    avg(daylight_h)                           AS daylight_h_per_day,
    avg(cloud_day_pct)                        AS cloud_day_pct,
    avg(uv3_h)       FILTER (WHERE has_uv)    AS uv3_h,
    avg(uv3_clear_h) FILTER (WHERE has_uv)    AS uv3_clear_h,
    -- fraction of useful UV hours lost to clouds
    1 - avg(uv3_h) FILTER (WHERE has_uv)
        / nullif(avg(uv3_clear_h) FILTER (WHERE has_uv), 0)
                                              AS cloud_loss_frac
FROM monthly m
JOIN staging.cities c USING (city_id)
GROUP BY ALL
ORDER BY c.lat, m.mon;
