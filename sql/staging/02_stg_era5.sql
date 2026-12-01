-- ERA5 por hora. Las marcas de tiempo son el FINAL de la hora acumulada.
CREATE OR REPLACE VIEW staging.era5_hourly AS
SELECT DISTINCT ON (e.city_id, e.time)
    e.city_id,
    e.time                              AS time_utc,
    e.shortwave_radiation::DOUBLE       AS ghi_wm2,        -- radiación global horizontal
    e.diffuse_radiation::DOUBLE         AS diffuse_wm2,
    e.cloud_cover::DOUBLE               AS cloud_pct,
    e.cloud_cover_low::DOUBLE           AS cloud_low_pct,
    e.sunshine_duration::DOUBLE / 3600  AS sunshine_h,
    e.temperature_2m::DOUBLE            AS temp_c,
    s.solar_elevation                   AS solar_elev_deg
FROM raw.era5 e
JOIN raw.solar_position s USING (city_id, time)
WHERE e.shortwave_radiation IS NOT NULL;
