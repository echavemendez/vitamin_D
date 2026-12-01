-- Por ciudad y año (con UV de CAMS): primer y último día con UVI >= 3, y la
-- racha más larga sin ninguna hora de síntesis (técnica gaps-and-islands).
CREATE OR REPLACE TABLE marts.synthesis_window AS
WITH d AS (
    SELECT city_id, local_date, year(local_date) AS yr, uv3_h > 0 AS ok
    FROM marts.daily_city
    WHERE has_uv
),
islands AS (
    SELECT *,
        -- la diferencia de numeraciones es constante dentro de cada racha
        row_number() OVER (PARTITION BY city_id ORDER BY local_date)
      - row_number() OVER (PARTITION BY city_id, ok ORDER BY local_date) AS grp
    FROM d
),
streaks AS (
    SELECT city_id, ok, grp,
           min(local_date) AS start_date,
           max(local_date) AS end_date,
           count(*)        AS n_days
    FROM islands
    GROUP BY city_id, ok, grp
),
per_year AS (
    SELECT city_id, yr,
           min(local_date) FILTER (WHERE ok) AS first_uv3_day,
           max(local_date) FILTER (WHERE ok) AS last_uv3_day,
           count(*) FILTER (WHERE ok)        AS uv3_days,
           count(*)                          AS days_observed
    FROM d
    GROUP BY ALL
),
winter AS (  -- racha sin síntesis que termina en cada año (el invierno que acaba ese año)
    SELECT city_id, year(end_date) AS yr, max(n_days) AS longest_no_uv3_streak
    FROM streaks
    WHERE NOT ok
    GROUP BY ALL
)
SELECT p.city_id, c.city_name, c.lat, p.yr,
       p.first_uv3_day, p.last_uv3_day, p.uv3_days, p.days_observed,
       w.longest_no_uv3_streak
FROM per_year p
JOIN staging.cities c USING (city_id)
LEFT JOIN winter w USING (city_id, yr)
ORDER BY c.lat, p.yr;
