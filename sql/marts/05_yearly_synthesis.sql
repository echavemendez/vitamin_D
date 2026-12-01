-- Climatología de 35 años con el UV reconstruido por el modelo (raw.uv_backcast).
-- Una fila por ciudad y año: horas y días con UVI >= 3, y la ventana de síntesis.
CREATE OR REPLACE TABLE marts.yearly_synthesis AS
WITH daily AS (
    SELECT
        b.city_id,
        (b.time_utc AT TIME ZONE 'Europe/Oslo')::DATE  AS local_date,
        count(*) FILTER (WHERE b.uvi_hat >= 3)         AS uv3_h,
        max(b.uvi_hat)                                 AS uvi_max
    FROM raw.uv_backcast b
    GROUP BY ALL
),
yearly AS (
    SELECT
        city_id,
        year(local_date)                          AS yr,
        count(*)                                  AS n_days,
        sum(uv3_h)                                AS uv3_hours,
        count(*) FILTER (WHERE uv3_h > 0)         AS uv3_days,
        min(local_date) FILTER (WHERE uv3_h > 0)  AS first_uv3_day,
        max(local_date) FILTER (WHERE uv3_h > 0)  AS last_uv3_day
    FROM daily
    GROUP BY ALL
)
SELECT
    y.*,
    c.city_name,
    c.lat,
    -- un año es completo si tiene datos para (casi) todos los días
    y.n_days >= 365                             AS complete_year,
    date_diff('day', y.first_uv3_day, y.last_uv3_day) + 1 AS window_days
FROM yearly y
JOIN staging.cities c USING (city_id)
ORDER BY c.lat, y.yr;
