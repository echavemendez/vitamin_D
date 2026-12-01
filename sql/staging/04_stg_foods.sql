-- Foods eligible for the diet optimizer.
-- Excludes supplements (modelled separately), infant food, powders and foods
-- without vitamin D or calorie data. Default portion is 100 g when none is listed.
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
  AND group_id NOT IN ('10.10', '11')          -- supplements, infant food
  AND lower(food_name) NOT LIKE '%powder%'
  -- liquid supplements classified as "miscellaneous ingredients" (e.g. Sanasol)
  AND NOT (group_id = '10.7' AND lower(food_name) LIKE '%vitamin%');
