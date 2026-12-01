SELECT *
FROM marts.fct_hourly
WHERE cloud_pct NOT BETWEEN 0 AND 100
   OR cloud_low_pct NOT BETWEEN 0 AND 100
   OR ghi_wm2 < 0
   OR uvi < 0 OR uvi > 15
   OR solar_elev_deg NOT BETWEEN -90 AND 90;
