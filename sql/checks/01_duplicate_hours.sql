SELECT city_id, time_utc, count(*) AS n
FROM marts.fct_hourly
GROUP BY ALL
HAVING count(*) > 1;
