-- UV relevante con el sol bajo el horizonte indicaría un desfase horario entre fuentes.
SELECT city_id, time_utc, solar_elev_deg, uvi
FROM marts.fct_hourly
WHERE solar_elev_deg < -2 AND uvi > 0.5;
