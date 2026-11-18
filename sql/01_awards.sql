-- One row per award, built from its transaction history.
--
-- Attributes come from the base action, because competition is decided when the
-- award is made. potential value is a running total on each transaction, so growth
-- compares the first and last rows. Summing it would count the award repeatedly.
CREATE OR REPLACE TABLE awards AS
WITH ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER earliest_first AS rank_from_start,
        ROW_NUMBER() OVER latest_first AS rank_from_end
    FROM transactions
    WINDOW
        earliest_first AS (PARTITION BY award_key ORDER BY action_date, is_base_action DESC, modification_number),
        latest_first AS (PARTITION BY award_key ORDER BY action_date DESC, modification_number DESC)
),
lifetime AS (
    SELECT
        award_key,
        SUM(obligation) AS obligated_in_window,
        COUNT(*) - 1 AS modification_count,
        COUNT(*) FILTER (WHERE action_type IN ('CHANGE ORDER', 'DEFINITIZE CHANGE ORDER')) AS change_orders,
        COUNT(*) FILTER (WHERE action_type LIKE 'ADDITIONAL WORK%') AS additional_work_actions,
        BOOL_OR(action_type LIKE 'TERMINATE FOR%') AS was_terminated
    FROM transactions
    GROUP BY award_key
)
SELECT
    first_action.award_key,
    first_action.piid,
    first_action.parent_piid,
    first_action.is_base_action AS base_action_in_window,
    first_action.action_date AS base_date,
    first_action.fiscal_year AS base_fiscal_year,
    first_action.office_code,
    first_action.office_name,
    first_action.recipient_uei,
    first_action.recipient_name,
    first_action.parent_group,
    first_action.psc,
    first_action.psc_group,
    first_action.psc_description,
    first_action.naics,
    first_action.award_type,
    first_action.vehicle_group,
    first_action.competition_class,
    first_action.extent_competed,
    first_action.set_aside_group,
    first_action.pricing_type,
    first_action.offers,
    first_action.cumulative_potential_value AS initial_value,
    last_action.cumulative_potential_value AS latest_value,
    last_action.cumulative_potential_value - first_action.cumulative_potential_value AS value_change,
    first_action.current_end_date AS initial_end_date,
    last_action.current_end_date AS latest_end_date,
    date_diff('day', first_action.current_end_date, last_action.current_end_date) AS schedule_change_days,
    last_action.action_date AS last_action_date,
    lifetime.obligated_in_window,
    lifetime.modification_count,
    lifetime.change_orders,
    lifetime.additional_work_actions,
    lifetime.was_terminated,
    CASE
        WHEN first_action.cumulative_potential_value < 25000 THEN '1. Under $25K'
        WHEN first_action.cumulative_potential_value < 250000 THEN '2. $25K to $250K'
        WHEN first_action.cumulative_potential_value < 1000000 THEN '3. $250K to $1M'
        WHEN first_action.cumulative_potential_value < 10000000 THEN '4. $1M to $10M'
        ELSE '5. Over $10M'
    END AS size_band
FROM ranked AS first_action
JOIN ranked AS last_action
    ON last_action.award_key = first_action.award_key AND last_action.rank_from_end = 1
JOIN lifetime
    ON lifetime.award_key = first_action.award_key
WHERE first_action.rank_from_start = 1;
