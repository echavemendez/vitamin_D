-- UV de CAMS (Copernicus). Mismo convenio horario que ERA5 en Open-Meteo.
--
-- Limpieza: CAMS tiene bloques corruptos (p. ej. Oslo y Kristiansand, 13-15 dic 2022)
-- donde el UV varía suavemente en torno a 2 de día y de noche, sin relación con el sol.
-- Regla: si un día tiene alguna hora con UVI > 0.5 y el sol bajo el horizonte,
-- se descarta el día completo (también sus horas diurnas, que tampoco son fiables).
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
