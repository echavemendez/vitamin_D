-- Cada ciudad debe tener todas las horas entre su primera y su última marca.
SELECT city_id,
       count(*)                                             AS n_hours,
       date_diff('hour', min(time_utc), max(time_utc)) + 1  AS expected
FROM marts.fct_hourly
GROUP BY city_id
HAVING count(*) <> date_diff('hour', min(time_utc), max(time_utc)) + 1;
