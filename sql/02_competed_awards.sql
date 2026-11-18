-- The population behind every competition metric. An offer count only speaks to
-- competition on awards that were competed, were first made inside the data, and
-- report the count on the award itself.
CREATE OR REPLACE VIEW competed_awards AS
SELECT
    *,
    offers = 1 AS is_one_offer
FROM awards
WHERE base_action_in_window
  AND competition_class = 'Competed'
  AND vehicle_group = 'Standalone award'
  AND offers IS NOT NULL
  AND initial_value > 0;
