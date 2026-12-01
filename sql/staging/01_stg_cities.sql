CREATE OR REPLACE VIEW staging.cities AS
SELECT id AS city_id, name AS city_name, lat, lon
FROM raw.cities;
