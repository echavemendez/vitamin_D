-- Alimentos aptos para el optimizador de dieta.
-- Se excluyen suplementos (se modelan aparte), comida infantil, polvos y alimentos
-- sin datos de vitamina D o calorías. La porción por defecto es 100 g si no hay otra.
CREATE OR REPLACE VIEW staging.foods AS
SELECT
    food_id,
    food_name,
    group_id,
    group_name,
    top_group_id,
    top_group_name,
    kcal_100g::DOUBLE                     AS kcal_100g,
    vitd_ug::DOUBLE                       AS vitd_ug_100g,
    protein_g::DOUBLE                     AS protein_g_100g,
    coalesce(portion_g, 100)::DOUBLE      AS portion_g,
    coalesce(portion_name, '100 g')       AS portion_name,
    top_group_id IN ('3', '4')            AS is_meat_or_fish,
    top_group_id IN ('1', '2')            AS is_dairy_or_egg,
    uri
FROM raw.foods
WHERE vitd_ug IS NOT NULL
  AND kcal_100g IS NOT NULL
  AND group_id NOT IN ('10.10', '11')          -- suplementos, comida infantil
  AND lower(food_name) NOT LIKE '%powder%'
  -- suplementos líquidos clasificados como "ingredientes varios" (p. ej. Sanasol)
  AND NOT (group_id = '10.7' AND lower(food_name) LIKE '%vitamin%');
